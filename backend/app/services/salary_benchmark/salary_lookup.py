#!/usr/bin/env python3
"""
Salary Benchmark Lookup Tool

Looks up company salary data for job evaluation and benchmarking.
Supports fuzzy company name matching and city-based filtering.

Ported from ai-job-search/tools/salary_lookup.py
"""
import json
import math
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Dict, List, Any


DATA_FILE = Path(__file__).parent / "salary_data.json"

# Common Nordic <-> anglicized spelling variants (extend as needed)
SPELLING_VARIANTS = {
    "ø": "o", "æ": "ae", "å": "aa",
    "ö": "o", "ä": "ae", "ü": "u",
    "þ": "th", "ð": "d",
}

# Legal suffixes and noise to strip when matching company names
STRIP_PATTERNS = [
    r"\ba/s\b", r"\baps\b", r"\bi/s\b", r"\bp/s\b", r"\bk/s\b",
    r"\bivs\b", r"\bamba\b", r"\ba\.m\.b\.a\.?\b",
    r"\(vg\)", r"\(.*?\)",  # (VG) and other parentheticals
    r"\bdanmark\b", r"\bdenmark\b", r"\bscandinavia\b", r"\bnordic\b",
    r"\bgroup\b", r"\bholding\b",
    r",\s*.*$",  # everything after comma (sub-entities)
]

# Indian Rupee variants (new)
CURRENCY_PREFIXES = ["₹", "Rs", "INR", "rs", "rs."]


@dataclass
class CompanyBenchmark:
    """Salary benchmark for a company."""
    company: str
    city: Optional[str]
    categories: Dict[str, Dict[str, Any]]
    index_baseline: float
    index_label: str


def fail_data_error(message: str) -> None:
    """Exit with a user-facing salary data setup error."""
    raise ValueError(f"invalid salary_data.json: {message}")


def collect_validation_issues(data: dict) -> tuple:
    """Return (errors, warnings) for the salary data shape."""
    errors = []
    warnings = []

    if not isinstance(data, dict):
        errors.append("top-level JSON value must be an object")
        return errors, warnings

    metadata = data.get("metadata", {})
    if metadata is not None and not isinstance(metadata, dict):
        errors.append("'metadata' must be an object when provided")
    elif isinstance(metadata, dict):
        baseline = metadata.get("index_baseline", 100)
        try:
            finite_baseline = math.isfinite(baseline)
        except (TypeError, OverflowError):
            finite_baseline = False
        if isinstance(baseline, bool) or not finite_baseline:
            errors.append("'metadata.index_baseline' must be a finite number")
        if not isinstance(metadata.get("index_label", "Index"), str):
            errors.append("'metadata.index_label' must be a string")

    companies = data.get("companies")
    if not isinstance(companies, list):
        errors.append("'companies' must be a list")
        return errors, warnings

    seen_companies = {}
    for index, entry in enumerate(companies, start=1):
        if not isinstance(entry, dict):
            errors.append(f"companies[{index}] must be an object")
            continue

        company = entry.get("company")
        if not isinstance(company, str) or not company.strip():
            errors.append(f"companies[{index}].company must be a non-empty string")
        else:
            key = company.lower()
            if key in seen_companies:
                warnings.append(
                    f"Duplicate company name '{company}' "
                    f"(companies[{seen_companies[key]}] and companies[{index}])"
                )
            else:
                seen_companies[key] = index

        city = entry.get("city")
        if city is not None and not isinstance(city, str):
            errors.append(f"companies[{index}].city must be a string when provided")

        categories = entry.get("categories", {})
        if categories is not None and not isinstance(categories, dict):
            errors.append(f"companies[{index}].categories must be an object when provided")
        elif categories:
            for cat_label, cat_data in categories.items():
                if not isinstance(cat_data, dict):
                    errors.append(
                        f"companies[{index}].categories.{cat_label} must be an object "
                        f"with 'count' and/or 'index' (got {type(cat_data).__name__})"
                    )
                    continue
                count = cat_data.get("count")
                if count is not None and not isinstance(count, (int, float)):
                    errors.append(
                        f"companies[{index}].categories.{cat_label}.count must be a "
                        f"number (got {type(count).__name__})"
                    )
                index_val = cat_data.get("index")
                if index_val is not None and not isinstance(index_val, (int, float, str)):
                    errors.append(
                        f"companies[{index}].categories.{cat_label}.index must be a "
                        f"number or string (got {type(index_val).__name__})"
                    )

    return errors, warnings


def validate_data(data: dict) -> dict:
    """Validate the salary data shape before lookups use it."""
    errors, _ = collect_validation_issues(data)
    if errors:
        fail_data_error(errors[0])
    return data


def read_raw_data() -> dict:
    """Load and JSON-parse salary_data.json."""
    if not DATA_FILE.exists():
        raise FileNotFoundError(
            "salary_data.json not found. "
            "This tool requires a salary data file at backend/app/services/salary_benchmark/salary_data.json"
        )
    try:
        with open(DATA_FILE, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        fail_data_error(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}")
    return data


def load_data() -> dict:
    """Load, parse, and validate salary_data.json for lookups."""
    return validate_data(read_raw_data())


def normalize(s: str) -> str:
    """Normalize string for robust fuzzy matching."""
    s = unicodedata.normalize("NFC", s.casefold()).strip()
    for pat in STRIP_PATTERNS:
        s = re.sub(pat, "", s)
    return "".join(
        char for char in s
        if char.isalnum() or unicodedata.category(char).startswith("M")
    )


def anglicize(s: str) -> str:
    """Fold Nordic spellings first, then accents for ASCII-typed queries."""
    s = s.lower()
    for danish, english in SPELLING_VARIANTS.items():
        s = s.replace(danish, english)
    return "".join(
        char for char in unicodedata.normalize("NFKD", s)
        if not unicodedata.combining(char)
    )


def extract_core_words(s: str) -> List[str]:
    """Extract meaningful words from a company name, ignoring noise."""
    s = unicodedata.normalize("NFC", s.casefold())
    for pat in STRIP_PATTERNS:
        s = re.sub(pat, "", s)
    s = "".join(
        char if char.isalnum() or unicodedata.category(char).startswith("M") else " "
        for char in s
    )
    words = s.split()
    return [w for w in words if len(w) > 1]


def match_score_optimized(
    q_norm: str, q_ang: str, q_words_set: set, q_words_ang_set: set,
    query: str, entry_name: str
) -> int:
    """Compute a match score between 0 and 100 using precalculated query values."""
    n_norm = normalize(entry_name)

    if not q_norm or not n_norm:
        return 0

    if q_norm == n_norm:
        return 100

    if q_norm in n_norm:
        ratio = len(q_norm) / len(n_norm)
        if len(q_norm) <= 4 and ratio < 0.5:
            n_words = set(extract_core_words(entry_name))
            if not q_words_set & n_words:
                pass
            else:
                return 80 + int(ratio * 10)
        else:
            return 80 + int(ratio * 10)
    if n_norm in q_norm:
        ratio = len(n_norm) / len(q_norm)
        if len(n_norm) <= 4 and ratio < 0.5:
            pass
        else:
            return 80 + int(ratio * 10)

    n_ang = anglicize(n_norm)
    if q_ang == n_ang:
        return 85
    if q_ang in n_ang or n_ang in q_ang:
        shorter = min(len(q_ang), len(n_ang))
        longer = max(len(q_ang), len(n_ang))
        if shorter <= 4 and shorter / longer < 0.5:
            n_words_ang = {anglicize(w) for w in extract_core_words(entry_name)}
            if q_words_ang_set & n_words_ang:
                return 75
        else:
            return 75

    n_words = set(extract_core_words(entry_name))
    if not q_words_set or not n_words:
        return 0

    overlap = q_words_set & n_words
    if not overlap:
        n_words_ang = {anglicize(w) for w in n_words}
        overlap = q_words_ang_set & n_words_ang

    if overlap:
        if len(q_words_set) == 1:
            q_word = list(q_words_set)[0]
            if q_word in n_words or anglicize(q_word) in {anglicize(w) for w in n_words}:
                return 70
            else:
                return 0

        coverage = len(overlap) / len(q_words_set)
        return int(30 + coverage * 40)

    return 0


def match_score(query: str, entry_name: str) -> int:
    """Compute a match score between 0 and 100 for ranking results."""
    q_norm = normalize(query)
    q_ang = anglicize(q_norm)
    q_words = extract_core_words(query)
    q_words_set = set(q_words)
    q_words_ang_set = {anglicize(w) for w in q_words}
    return match_score_optimized(q_norm, q_ang, q_words_set, q_words_ang_set, query, entry_name)


def search_company(
    data: dict, query: str, city: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Search for a company by name. Returns matching entries sorted by relevance."""
    companies = data.get("companies", [])
    scored = []

    # Pre-calculate query representations once to avoid redundant computations
    q_norm = normalize(query)
    q_ang = anglicize(q_norm)
    q_words = extract_core_words(query)
    q_words_set = set(q_words)
    q_words_ang_set = {anglicize(w) for w in q_words}

    for entry in companies:
        if city:
            city_lower = city.lower()
            entry_city = (entry.get("city") or "").lower()
            if city_lower not in entry_city and anglicize(city_lower) not in anglicize(entry_city):
                continue

        score = match_score_optimized(q_norm, q_ang, q_words_set, q_words_ang_set, query, entry["company"])
        if score > 0:
            scored.append((score, entry))

    scored.sort(key=lambda x: (-x[0], x[1]["company"]))

    min_score = 30
    return [entry for score, entry in scored if score >= min_score]


def format_entry(entry: dict, metadata: dict) -> str:
    """Format a single company entry for display."""
    metadata = metadata or {}
    lines = []
    lines.append(f"\n{'='*60}")
    lines.append(f"  {entry['company']}")
    if entry.get("city"):
        lines.append(f"  Location: {entry['city']}")
    lines.append(f"{'='*60}")

    # Get category data
    categories = entry.get("categories") or {}
    if not categories:
        # Fallback: treat any numeric fields as categories
        skip_keys = {"company", "city", "categories"}
        for key, value in entry.items():
            if key not in skip_keys and isinstance(value, dict):
                categories[key] = value

    if categories:
        index_label = metadata.get("index_label", "Index")
        baseline = metadata.get("index_baseline", 100)

        lines.append(f"  {'Category':<22} {'Count':>6} {index_label:>8}  {'vs Baseline':>10}")
        lines.append(f"  {'-'*50}")

        suppressed = False
        for label, data_item in categories.items():
            display_label = label.replace("_", " ").title()
            count = data_item.get("count")
            index_val = data_item.get("index")
            if count is not None or index_val is not None:
                count_str = str(count) if count is not None else "-"
                if isinstance(index_val, (int, float)):
                    index_str = f"{index_val:.1f}"
                    if baseline == 0:
                        diff_str = ""
                    else:
                        diff_pct = ((index_val - baseline) / baseline) * 100
                        sign = "+" if diff_pct >= 0 else ""
                        diff_str = f"{sign}{diff_pct:.1f}%"
                elif index_val is not None:
                    index_str = str(index_val)
                    diff_str = ""
                elif "index" not in data_item:
                    index_str = "-"
                    diff_str = ""
                else:
                    index_str = "N/A*"
                    diff_str = ""
                    suppressed = True
                lines.append(f"  {display_label:<22} {count_str:>6} {index_str:>8}  {diff_str:>10}")

        lines.append("")
        if suppressed:
            lines.append("  * N/A = Too few employees to publish (privacy)")
        if metadata.get("baseline_description"):
            lines.append(f"  {metadata['baseline_description']}")
        else:
            lines.append(f"  {index_label} {baseline} = baseline")
    else:
        skip_keys = {"company", "city", "categories"}
        for key, value in entry.items():
            if key not in skip_keys:
                display_key = key.replace("_", " ").title()
                lines.append(f"  {display_key}: {value}")

    return "\n".join(lines)


class SalaryBenchmarkService:
    """Service for salary benchmarking in job evaluation."""

    def __init__(self, data: Optional[dict] = None):
        """Initialize with salary data. If None, loads from default file."""
        self._data = data or load_data()
        self._metadata = self._data.get("metadata", {})

    def find_company(
        self, company: str, city: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Find salary benchmark for a company.

        Args:
            company: Company name to look up
            city: Optional city filter (for multi-location companies)

        Returns:
            Company benchmark dict or None if not found
        """
        results = search_company(self._data, company, city)
        return results[0] if results else None

    def get_salary_range(
        self, company: str, role: Optional[str] = None, city: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get salary range for a company and optional role/category.

        Args:
            company: Company name
            role: Optional role title to look up specific category
            city: Optional city filter

        Returns:
            Dict with min, max, currency, and benchmark info
        """
        entry = self.find_company(company, city)
        if not entry:
            return {
                "company": company,
                "found": False,
                "min": None,
                "max": None,
                "currency": "USD",
                "benchmark_index": None,
            }

        categories = entry.get("categories", {}) or {}

        if role:
            # Try exact role match
            role_key = role
            for key in categories:
                if key.lower() == role.lower():
                    role_key = key
                    break

            category = categories.get(role_key, categories.get("Software Engineer", {}))
            if category:
                index_val = category.get("index")
                return {
                    "company": entry["company"],
                    "found": True,
                    "min": None,  # We only have benchmarks, not actual ranges
                    "max": None,
                    "currency": "USD",
                    "benchmark_index": float(index_val) if index_val else None,
                    "category": role_key,
                    "count": category.get("count"),
                }

        # Default: return benchmark index for the company
        index_val = list(categories.values())[0].get("index") if categories else None
        return {
            "company": entry["company"],
            "found": True,
            "min": None,
            "max": None,
            "currency": "USD",
            "benchmark_index": float(index_val) if index_val else None,
        }

    def format_company(self, company: str, city: Optional[str] = None) -> str:
        """Format company benchmark for display."""
        entry = self.find_company(company, city)
        if not entry:
            return f"No benchmark found for '{company}'"
        return format_entry(entry, self._metadata)


# Global instance (lazy loaded)
_service_instance: Optional[SalaryBenchmarkService] = None


def get_salary_benchmark_service() -> SalaryBenchmarkService:
    """Get or create the global salary benchmark service."""
    global _service_instance
    if _service_instance is None:
        _service_instance = SalaryBenchmarkService()
    return _service_instance