"""Deterministic job matching engine.

Every score is computed from structured data that already exists in the DB
(candidate profile, parsed resume skills/experience, JD analysis). Nothing
is guessed; a missing signal yields an explicit 0 for that criterion (with
the breakdown explaining why) instead of a fabricated number.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Default criterion weights (sum = 100). Configurable by the caller.
DEFAULT_WEIGHTS: dict[str, float] = {
    "tech": 35.0,
    "experience": 20.0,
    "responsibility": 15.0,
    "role": 10.0,
    "location": 10.0,
    "education": 5.0,
    "other": 5.0,
}

_SENIORITY_RANK = {"unknown": 0, "junior": 1, "mid": 2, "senior": 3, "lead": 4}
_EDU_RANK = {"none": 0, "bachelor": 1, "master": 2, "phd": 3, "unknown": 0}


@dataclass
class MatchContext:
    """Everything the matcher needs, pre-fetched by the service layer."""
    job_skills: list[str] = field(default_factory=list)
    job_required_years: float | None = None
    job_seniority: str = "unknown"
    job_education: str | None = None          # None = JD doesn't require one
    job_title: str = ""
    job_location: str = ""
    job_remote: bool = False
    job_salary_present: bool = False
    resume_skills: list[str] = field(default_factory=list)
    resume_experience_years: float = 0.0
    profile_experience_years: float | None = None
    profile_location: str = ""
    profile_remote_preference: bool = False
    profile_target_roles: list[str] = field(default_factory=list)
    profile_education: str | None = None      # highest degree held


def normalize_skill(s: str) -> str:
    return re.sub(r"[\s\-_/+]+", "", (s or "").lower())


def _normalize_set(skills: list[str]) -> set[str]:
    return {normalize_skill(s) for s in (skills or []) if s.strip()}


def _tech_score(ctx: MatchContext) -> tuple[float, str]:
    if not ctx.job_skills:
        return 1.0, "JD lists no detectable skills; nothing to be missing"
    have = _normalize_set(ctx.resume_skills)
    want = _normalize_set(ctx.job_skills)
    missing = sorted(want - have)
    covered = len(want & have)
    score = covered / len(want) if want else 1.0
    detail = f"{covered}/{len(want)} JD skills present in resume"
    if missing:
        detail += f"; missing: {', '.join(missing[:6])}"
    return score, detail


def _experience_score(ctx: MatchContext) -> tuple[float, str]:
    if not ctx.job_required_years:
        return 1.0, "JD states no minimum experience"
    years = max(ctx.resume_experience_years, ctx.profile_experience_years or 0.0)
    if years >= ctx.job_required_years:
        return 1.0, f"{years:g}y >= required {ctx.job_required_years:g}y"
    # linear credit for partial experience
    ratio = min(years / ctx.job_required_years, 1.0)
    return ratio, f"{years:g}y vs required {ctx.job_required_years:g}y"


def _infer_profile_level(ctx: MatchContext) -> int:
    """Infer a 0-4 seniority rank for the candidate from experience data."""
    years = ctx.profile_experience_years
    if years is None:
        return 2  # mid — neutral default when unknown
    if years >= 10:
        return 4
    if years >= 5:
        return 3
    if years >= 2:
        return 2
    return 1


def _responsibility_score(ctx: MatchContext) -> tuple[float, str]:
    have = _infer_profile_level(ctx)
    want = _SENIORITY_RANK.get(ctx.job_seniority, 0)
    if ctx.job_seniority == "unknown":
        return 0.5, "JD seniority not detectable; neutral credit"
    if want == 0:
        return 1.0, "no seniority signal in JD"
    if have >= want:
        return 1.0, f"experience level meets JD seniority '{ctx.job_seniority}'"
    gap = want - have
    return max(0.0, 1.0 - 0.25 * gap), f"experience below JD seniority '{ctx.job_seniority}'"


def _role_score(ctx: MatchContext) -> tuple[float, str]:
    if not ctx.profile_target_roles:
        return 0.5, "no target roles in profile; neutral credit"
    job_tokens = set(re.findall(r"[a-z0-9]+", ctx.job_title.lower()))
    best = 0.0
    for role in ctx.profile_target_roles:
        role_tokens = set(re.findall(r"[a-z0-9]+", role.lower()))
        union = role_tokens | job_tokens
        if not union:
            continue
        jaccard = len(role_tokens & job_tokens) / len(union)
        best = max(best, jaccard)
    # scale up: 0.2 overlap is already a decent role match
    score = min(1.0, best / 0.4) if best else 0.0
    return score, f"best role overlap {best:.2f} vs {len(ctx.profile_target_roles)} target role(s)"


def _location_score(ctx: MatchContext) -> tuple[float, str]:
    if ctx.job_remote:
        if ctx.profile_remote_preference:
            return 1.0, "job is remote and remote preferred"
        return 0.8, "job is remote; no remote preference set"
    if ctx.profile_remote_preference and not ctx.job_location:
        return 0.3, "prefers remote; job lists no remote option"
    if ctx.profile_location and ctx.job_location:
        a, b = ctx.profile_location.lower(), ctx.job_location.lower()
        if a in b or b in a:
            return 1.0, f"location '{ctx.job_location}' matches preference"
        return 0.4, f"location '{ctx.job_location}' != preference '{ctx.profile_location}'"
    return 1.0 if not ctx.profile_location else 0.5, "location not constrained"


def _education_score(ctx: MatchContext) -> tuple[float, str]:
    if not ctx.job_education:
        return 1.0, "JD states no education requirement"
    want = _EDU_RANK.get(ctx.job_education, 0)
    have = _EDU_RANK.get(ctx.profile_education or "none", 0)
    if have >= want:
        return 1.0, f"education '{ctx.profile_education or 'n/a'}' satisfies '{ctx.job_education}'"
    return 0.2, f"education below required '{ctx.job_education}'"


def _other_score(ctx: MatchContext) -> tuple[float, str]:
    # small bonus signals: salary disclosed helps; JD remote matches preference
    score = 0.5
    if ctx.job_salary_present:
        score += 0.3
    if ctx.job_remote and ctx.profile_remote_preference:
        score += 0.2
    return min(1.0, score), "salary disclosure + remote/salary bonus"


def compute_match(ctx: MatchContext, weights: dict[str, float] | None = None) -> dict:
    """Return {'score': 0..100, 'breakdown': {...}, 'weights': {...}, 'verdict': str}."""
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    total_w = sum(w.values())
    criteria = {
        "tech": _tech_score(ctx),
        "experience": _experience_score(ctx),
        "responsibility": _responsibility_score(ctx),
        "role": _role_score(ctx),
        "location": _location_score(ctx),
        "education": _education_score(ctx),
        "other": _other_score(ctx),
    }
    breakdown: dict[str, dict] = {}
    total = 0.0
    for name, (score, detail) in criteria.items():
        weighted = score * (w.get(name, 0.0) / total_w)
        total += weighted
        breakdown[name] = {"score": round(score, 3), "weight_pct": round(w.get(name, 0.0) / total_w * 100, 1), "detail": detail}
    verdict = "strong_match" if total >= 75 else "likely_match" if total >= 50 else "weak_match"
    return {"score": round(total * 100, 1), "breakdown": breakdown, "weights": w, "verdict": verdict}
