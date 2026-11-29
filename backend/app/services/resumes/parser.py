"""Resume parsing: extract text and skills from PDF / DOCX files.

Design rule from the master prompt: Resume Intelligence must never fabricate.
Therefore the extraction path is deterministic (regex / section heuristics on
extracted text). An LLM may only *rephrase* what is present; it can add no
fact. The structured output records `source` so callers can tell.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

from pypdf import PdfReader

try:
    import docx  # python-docx
except ImportError:  # pragma: no cover
    docx = None

# Common skills / tools list for deterministic scan. Extend as needed.
SKILL_KEYWORDS: list[str] = [
    "python", "javascript", "typescript", "java", "c++", "c#", "go", "golang",
    "rust", "ruby", "php", "swift", "kotlin", "scala", "r", "matlab",
    "sql", "postgresql", "mysql", "sqlite", "mongodb", "redis", "dynamodb",
    "aws", "gcp", "azure", "docker", "kubernetes", "terraform", "ansible",
    "git", "linux", "unix", "bash", "powershell",
    "react", "vue", "angular", "node.js", "nodejs", "next.js", "nextjs",
    "fastapi", "flask", "django", "spring", "express", "graphql", "rest",
    "machine learning", "deep learning", "pytorch", "tensorflow", "nlp",
    "llm", "rag", "pandas", "numpy", "scikit-learn", "scikit learn",
    "kafka", "rabbitmq", "elasticsearch", "spark", "hadoop", "airflow",
    "ci/cd", "cicd", "jira", "confluence", "figma",
    "communication", "leadership", "mentoring", "project management",
    "agile", "scrum", "system design", "testing", "pytest", "unit testing",
]


@dataclass
class ParsedResume:
    text: str = ""
    sections: dict[str, str] = field(default_factory=dict)
    skills: list[str] = field(default_factory=list)
    parser: str = "none"  # "pypdf" | "python-docx" | "plain-text" | "llm"

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "sections": self.sections,
            "skills": self.skills,
            "parser": self.parser,
        }


_SECTION_HEADERS = [
    ("experience", r"\b(work\s+experience|professional\s+experience|experience|employment)\b"),
    ("skills", r"\b(technical\s+skills|skills|technologies|tech\s+stack)\b"),
    ("education", r"\b(education|academic|degree)\b"),
    ("projects", r"\b(projects|personal\s+projects)\b"),
    ("certifications", r"\b(certifications|certificates|licenses)\b"),
]


def _extract_sections(text: str) -> dict[str, str]:
    """Heuristic: split on uppercase section headers. Best-effort, deterministic."""
    lines = text.splitlines()
    sections: dict[str, list[str]] = {}
    current = "preamble"
    current_lower = current
    for line in lines:
        m = re.match(r"^\s*([A-Z][A-Z &]{2,40})\s*[:\-]?\s*$", line)
        if m:
            header = m.group(1).strip().lower()
            matched = None
            for key, pattern in _SECTION_HEADERS:
                if re.search(pattern, header, re.IGNORECASE):
                    matched = key
                    break
            current = matched or header
            current_lower = current
            sections.setdefault(current, [])
            continue
        if line.strip():
            sections.setdefault(current_lower, []).append(line.strip())
    return {k: "\n".join(v) for k, v in sections.items() if v}


def _scan_skills(text: str) -> list[str]:
    lowered = text.lower()
    found: list[str] = []
    for skill in SKILL_KEYWORDS:
        # Word-boundary match, case-insensitive, no false positives on substrings
        if re.search(rf"(?<![\w]){re.escape(skill.lower())}(?![\w])", lowered):
            found.append(skill)
    return found


def parse_pdf(file_bytes: bytes) -> ParsedResume:
    reader = PdfReader(stream=io.BytesIO(file_bytes))
    text = "\n".join((page.extract_text() or "").strip() for page in reader.pages)
    parsed = ParsedResume(text=text, parser="pypdf")
    parsed.sections = _extract_sections(text)
    parsed.skills = _scan_skills(text)
    return parsed


def parse_docx(file_bytes: bytes) -> ParsedResume:
    if docx is None:  # pragma: no cover
        raise ValueError("python-docx is not installed")
    import io

    document = docx.Document(io.BytesIO(file_bytes))
    parts: list[str] = []
    for block in document.element.body:
        # Paragraphs and tables in document order.
        text = block.text if hasattr(block, "text") else None
        if text:
            parts.append(text)
        elif "TABLE" in str(block.tag).upper():
            for row in block.findall(".//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"):
                parts.append("".join(row.itertext()))
    text = "\n".join(parts)
    parsed = ParsedResume(text=text, parser="python-docx")
    parsed.sections = _extract_sections(text)
    parsed.skills = _scan_skills(text)
    return parsed


def parse_plain_text(file_bytes: bytes) -> ParsedResume:
    text = file_bytes.decode("utf-8", errors="replace")
    parsed = ParsedResume(text=text, parser="plain-text")
    parsed.sections = _extract_sections(text)
    parsed.skills = _scan_skills(text)
    return parsed


from app.services.resumes.cache import content_hash, is_cache_valid

_parse_cache: dict[str, tuple[ParsedResume, float]] = {}

def parse_resume(file_bytes: bytes, filename: str) -> ParsedResume:
    # Check cache
    h = content_hash(file_bytes)
    if h in _parse_cache and is_cache_valid(_parse_cache[h]):
        return _parse_cache[h][0]

    lower = filename.lower()
    if lower.endswith(".pdf"):
        res = parse_pdf(file_bytes)
    elif lower.endswith(".docx"):
        res = parse_docx(file_bytes)
    elif lower.endswith(".txt") or lower.endswith(".md"):
        res = parse_plain_text(file_bytes)
    else:
        raise ValueError(f"Unsupported resume format: {filename}")

    # Cache result
    from datetime import datetime, timezone
    _parse_cache[h] = (res, datetime.now(timezone.utc).timestamp())
    return res
