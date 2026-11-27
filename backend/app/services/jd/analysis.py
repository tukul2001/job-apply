"""Deterministic JD analysis (no AI, no fabrication).

Extracts structured requirements from a job description using rules over the
text. The output is always grounded in what the JD actually says; missing
signals stay `None`/empty rather than being invented.
"""
from __future__ import annotations

import re

from app.services.resumes.parser import SKILL_KEYWORDS

_EXPERIENCE_RE = re.compile(
    r"\b(\d{1,3})\+?\s*(?:-\s*(\d{1,3})\+?)?\s*(?:\+?\s*)?(years?|yrs?|y|year)\b",
    re.IGNORECASE,
)

_SENIORITY_TERMS = [
    ("lead", ["lead", "principal", "staff"]),
    ("senior", ["senior", "sr.", "sr ", "sr,"]),
    ("mid", ["mid-level", "mid level", "intermediate", "mid"]),
    ("junior", ["junior", "jr.", "entry-level", "entry level", "associate"]),
]

_EDUCATION_LEVELS = [
    ("phd", "ph.d.", "doctorate", "doctoral"),
    ("master", "master", "m.s.", "m.sc.", "m.sci.", "m.eng", "mba"),
    ("bachelor", "bachelor", "b.s.", "b.sc.", "b.tech", "undergraduate"),
]

_EDUCATION_REQUIRED_RE = re.compile(
    r"required|mandatory|must have", re.IGNORECASE
)
_SOFT_SKILLS = [
    "communication", "teamwork", "leadership", "problem solving", "problem-solving",
    "collaboration", "agile", "stakeholder management", "mentoring",
    "time management", "project management", "critical thinking",
]


def _lower(text: str) -> str:
    return (text or "").lower()


def _extract_skills(text: str) -> list[str]:
    low = _lower(text)
    found: list[str] = []
    for skill in SKILL_KEYWORDS:
        # word-boundary match so "go" doesn't match "google"
        pattern = r"(?<![\w])" + re.escape(skill.lower()) + r"(?![\w])"
        if re.search(pattern, low):
            found.append(skill)
    # de-dupe case-insensitively, keep original casing from SKILL_KEYWORDS
    seen: set[str] = set()
    out: list[str] = []
    for s in found:
        k = s.lower()
        if k not in seen:
            seen.add(k)
            out.append(s)
    return out


def _extract_experience_years(text: str) -> float | None:
    low = _lower(text)
    matches = list(_EXPERIENCE_RE.finditer(low))
    if not matches:
        return None
    # "x years" (no range) -> x; "x-y years" -> x (minimum requirement)
    return float(matches[0].group(1))


def _extract_seniority(text: str) -> str:
    low = " " + _lower(text) + " "
    # most senior first so "senior staff" -> lead/staff wins
    for level, terms in _SENIORITY_TERMS:
        for term in terms:
            if re.search(r"(?<![\w])" + re.escape(term) + r"(?![\w])", low):
                return level
    return "unknown"


def _extract_education(text: str) -> tuple[str, bool]:
    """Returns (highest degree mentioned, whether the JD says it is required)."""
    low = _lower(text)
    required = bool(_EDUCATION_REQUIRED_RE.search(low))
    # rank 3 > 2 > 1
    for rank, (label, *terms) in enumerate(_EDUCATION_LEVELS, start=1):
        for term in terms:
            if re.search(r"(?<![\w])" + re.escape(term) + r"(?![\w])", low):
                # a higher-mentioned degree wins: check the list top-down
                if rank == 3:
                    return "phd", required
                if rank == 2:
                    return "master", required
                return "bachelor", required
    return "unknown", required


def _extract_soft_skills(text: str) -> list[str]:
    low = _lower(text)
    out: list[str] = []
    for skill in _SOFT_SKILLS:
        pattern = r"(?<![\w])" + re.escape(skill) + r"(?![\w])"
        if re.search(pattern, low):
            out.append(skill)
    return out


def analyze_jd(description: str | None, title: str | None = None) -> dict:
    """Deterministic JD analysis. Always safe to call; never raises on input."""
    text = description or ""
    combined = f"{title or ''}\n{text}"
    low = _lower(combined)
    required = bool(_EDUCATION_REQUIRED_RE.search(low))

    skills = _extract_skills(combined)
    years = _extract_experience_years(combined)
    seniority = _extract_seniority(combined)
    edu_level, edu_required = _extract_education(combined)
    soft = _extract_soft_skills(combined)

    return {
        "skills": skills,
        "required_years": years,
        "seniority": seniority,
        "education_required": edu_level if edu_required else None,
        "education_mentioned": edu_level,
        "soft_skills": soft,
        # deterministic = always reproducible, explainable
        "method": "deterministic",
    }
