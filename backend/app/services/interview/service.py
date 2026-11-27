"""Interview preparation: session generation, answer coaching, debrief.

Grounded by construction:
- technical questions come from the job's extracted JD skills;
- behavioral questions come from the JD's soft-skill signals;
- suggested outlines reference only skills the CANDIDATE actually has;
- the JD description enters the LLM as fenced untrusted content;
- with no provider configured everything still works deterministically and
  the session records source="deterministic".
"""
from __future__ import annotations

import copy

from fastapi import HTTPException
from sqlalchemy.orm import Session as DbSession

from app.models.interview import InterviewSession
from app.models.jd import JDAnalysis
from app.models.models import CandidateProfile, Job
from app.services.ai.llm import LLMTask
from app.services.ai.service import ai_service

_TECH_STEMS = [
    "Walk me through how you have used {skill} in a real project.",
    "What is the most challenging problem you solved with {skill}, and how?",
    "How do you test and debug work involving {skill}?",
    "Explain {skill} to a non-technical stakeholder.",
]
_BEHAVIORAL_STEMS = [
    "Tell me about a time you had to apply {trait} under a deadline.",
    "Describe a conflict you resolved using {trait}.",
    "Give an example of when {trait} changed the outcome of a project.",
]


def _jd_for(db: DbSession, user_id: int, job: Job) -> JDAnalysis:
    from app.services.jd.service import analyze_job

    return analyze_job(db, user_id, job.id)


def _profile_skills(db: DbSession, user_id: int) -> list[str]:
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
    return list(profile.skills or []) if profile else []


def _deterministic_questions(jd: JDAnalysis, own_skills: list[str], count: int) -> list[dict]:
    own_lower = {s.lower() for s in own_skills}
    jd_skills = [s for s in (jd.job_skills or [])]
    soft = [s for s in (jd.soft_skills or []) if isinstance(s, str)]

    questions: list[dict] = []
    tech_alloc = max(1, (count * 2) // 3)
    for i, skill in enumerate(jd_skills[:tech_alloc]):
        stem = _TECH_STEMS[i % len(_TECH_STEMS)].format(skill=skill)
        own = " (you list this skill — answer from your own project)" if skill.lower() in own_lower else (
            " (not in your profile — be honest about transferable experience)"
        )
        questions.append({"question": stem + own, "focus": "technical", "skill": skill})
    if len(jd_skills) < tech_alloc and own_skills:
        extra = [s for s in own_skills if s.lower() not in {x.lower() for x in jd_skills}]
        for s in extra[: tech_alloc - len(jd_skills)]:
            questions.append(
                {"question": _TECH_STEMS[0].format(skill=s) + " (your own skill, likely relevant)", "focus": "technical", "skill": s}
            )

    beh_alloc = count - len(questions)
    traits = soft or ["ownership", "communication", "collaboration"]
    for i, trait in enumerate(traits[: max(0, beh_alloc)]):
        questions.append(
            {"question": _BEHAVIORAL_STEMS[i % len(_BEHAVIORAL_STEMS)].format(trait=trait), "focus": "behavioral", "skill": trait}
        )

    if not questions:
        for i in range(count):
            questions.append(
                {"question": _BEHAVIORAL_STEMS[i % len(_BEHAVIORAL_STEMS)].format(trait="ownership"), "focus": "behavioral", "skill": "ownership"}
            )
    return questions[:count]


def _deterministic_summary(job: Job | None, jd: JDAnalysis | None, own_skills: list[str]) -> str:
    lines = ["PREP PLAN (deterministic — no AI provider configured)"]
    if job:
        lines.append(f"Role: {job.title}" + (f" at {job.company}" if job.company else ""))
    if jd is not None:
        missing = [s for s in (jd.job_skills or []) if s.lower() not in {x.lower() for x in own_skills}]
        covered = [s for s in (jd.job_skills or []) if s.lower() in {x.lower() for x in own_skills}]
        lines.append(f"Skills you can speak to directly: {', '.join(covered) if covered else 'none detected in profile'}")
        if missing:
            lines.append(f"Skills to review before the interview: {', '.join(missing)}")
        if jd.required_years is not None:
            lines.append(f"The role asks for {jd.required_years:g} years of experience.")
        if jd.seniority and jd.seniority != "unknown":
            lines.append(f"Seniority signal: {jd.seniority}.")
    lines.append("Tip: answer with specific situations, actions and results from your own experience only.")
    return "\n".join(lines)


_INTERVIEW_SYSTEM = (
    "You are an interview coach. Generate interview questions strictly relevant to the "
    "role described in the fenced job-posting data and the candidate's own skill list. "
    "HARD RULE: never reference or invent candidate experience; questions may only probe "
    "what the candidate could answer from their own background. Return one question per "
    "line, no numbering, each prefixed by TECHNICAL: or BEHAVIORAL:."
)


class _TopicJD:
    """Stands in for a JDAnalysis when the session practices a freeform topic,
    so the deterministic generator can reuse the same stems."""

    def __init__(self, topic: str):
        tokens = [t.strip().lower() for t in topic.replace(" and ", ",").split(",") if t.strip()]
        self.job_skills = tokens[:10]
        self.soft_skills: list[str] = []
        self.required_years = None
        self.seniority = "unknown"


def create_session(
    db: DbSession,
    user_id: int,
    job_id: int | None = None,
    topic: str | None = None,
    count: int = 6,
    use_llm: bool = True,
) -> InterviewSession:
    job = None
    jd = None
    if job_id:
        job = db.get(Job, job_id)
        if job is None or (job.user_id is not None and job.user_id != user_id):
            raise HTTPException(status_code=404, detail="Job not found")
        jd = _jd_for(db, user_id, job)
    if job is None and not topic:
        raise HTTPException(status_code=422, detail="Provide job_id or topic")

    own = _profile_skills(db, user_id)

    def deterministic() -> list[dict]:
        source_jd = jd if jd is not None else _TopicJD(topic or "")
        return _deterministic_questions(source_jd, own, count)

    questions: list[dict] = []
    source = "deterministic"
    if use_llm:
        untrusted = [job.description or "", job.title or ""] if job is not None else [topic or ""]
        prompt = (
            f"Generate {count} interview questions for "
            + (f"this role." if job is not None else f"the topic '{topic}'.")
            + f" Candidate's own skills: {', '.join(own) if own else 'unknown'}. "
            "Mix technical and behavioral questions. Return only the question lines."
        )
        result = ai_service.run(
            LLMTask.INTERVIEW_PREP,
            prompt=prompt,
            system=_INTERVIEW_SYSTEM,
            untrusted_content=untrusted,
            fallback=deterministic,
        )
        if result.source != "deterministic":
            source = result.source
            for raw in [ln.strip() for ln in result.value.splitlines() if ln.strip()][:count]:
                if raw.upper().startswith("TECHNICAL:"):
                    questions.append({"question": raw[10:].strip(), "focus": "technical"})
                elif raw.upper().startswith("BEHAVIORAL:"):
                    questions.append({"question": raw[11:].strip(), "focus": "behavioral"})
                else:
                    questions.append({"question": raw, "focus": "mixed"})
            if not questions:
                source = "deterministic"
    if not questions:
        questions = deterministic()
        source = "deterministic"

    numbered = [{"id": i + 1, "user_answer": None, "feedback": None, **q} for i, q in enumerate(questions)]
    session = InterviewSession(
        user_id=user_id,
        job_id=job.id if job else None,
        topic=topic,
        mode=_mode_for(questions),
        questions=numbered,
        source=source,
        summary=_deterministic_summary(job, jd, own) if jd is not None or job is not None else f"Practice on: {topic}",
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def _mode_for(questions: list[dict]) -> str:
    kinds = {q.get("focus") for q in questions}
    if kinds == {"technical"}:
        return "technical"
    if kinds == {"behavioral"}:
        return "behavioral"
    return "mixed"


def answer_question(db: DbSession, user_id: int, session_id: int, question_id: int, answer: str, use_llm: bool = True) -> InterviewSession:
    s = get_session(db, user_id, session_id)
    # Deep copy: mutating the stored list's inner dicts in place would also
    # mutate the value SQLAlchemy compares against, hiding the change.
    qs = copy.deepcopy(list(s.questions or []))
    target = next((q for q in qs if q.get("id") == question_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Question not found in session")

    deterministic = lambda: (
        f"Noted. Keep your answer to a concrete situation, the action you personally took, "
        f"and a measurable result — from real experience only."
    )
    if use_llm:
        result = ai_service.run(
            LLMTask.INTERVIEW_PREP,
            prompt=(
                "Give one short, useful coaching note (max 50 words) on this interview answer. "
                "Point out one strength and one gap. Never invent facts about the candidate.\n"
                f"Question: {target['question']}\nAnswer: {answer[:2000]}"
            ),
            system="You are an interview coach. Feedback must be specific, honest, and grounded only in the answer text given.",
            fallback=deterministic,
        )
        target["user_answer"] = answer
        target["feedback"] = result.value
        target["feedback_source"] = result.source
    else:
        target["user_answer"] = answer
        target["feedback"] = deterministic()
        target["feedback_source"] = "deterministic"

    # Reassign to flag JSON column as modified
    s.questions = list(qs)
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def complete_session(db: DbSession, user_id: int, session_id: int, score: float | None = None) -> InterviewSession:
    s = get_session(db, user_id, session_id)
    if score is not None and not (0 <= score <= 100):
        raise HTTPException(status_code=422, detail="score must be 0..100")
    s.status = "COMPLETED"
    if score is not None:
        s.score = score
    qs = list(s.questions or [])
    answered = [q for q in qs if q.get("user_answer")]
    s.summary = (
        (s.summary + "\n\n") if s.summary else ""
    ) + f"Debrief: {len(answered)} of {len(qs)} questions answered."
    # Reassign to flag JSON column as modified
    s.questions = qs
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def get_session(db: DbSession, user_id: int, session_id: int) -> InterviewSession:
    s = db.query(InterviewSession).filter(
        InterviewSession.id == session_id, InterviewSession.user_id == user_id
    ).first()
    if s is None:
        raise HTTPException(status_code=404, detail="Interview session not found")
    return s


def list_sessions(db: DbSession, user_id: int) -> list[InterviewSession]:
    return (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == user_id)
        .order_by(InterviewSession.created_at.desc())
        .all()
    )


def delete_session(db: DbSession, user_id: int, session_id: int) -> None:
    db.delete(get_session(db, user_id, session_id))
    db.commit()
