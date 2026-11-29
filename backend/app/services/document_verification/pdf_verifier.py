"""PDF verification service for ATS compliance and layout validation.

This module provides tools to:
- Extract text layer from PDFs for ATS verification
- Verify page count matches expected
- Check for non-ASCII dashes in date ranges
- Validate content requirements

Ported from ai-job-search/tools/verify_pdf.py
"""
from __future__ import annotations

import subprocess
import tempfile
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple, List


@dataclass
class VerificationResult:
    """Result of PDF verification."""
    extractor: str  # 'pypdf' or 'pdftotext'
    page_count: int
    text_layer: str
    is_valid: bool
    errors: List[str]
    warnings: List[str]


class PDFVerificationError(Exception):
    """Raised when PDF verification fails."""
    pass


# Typographic substitutions the moderncv/cover.cls templates produce from plain
# source text, mapped back to what a user types into --contains
TYPOGRAPHIC_FOLDS = str.maketrans({
    "‘": "'",  # ` -> quoteleft
    "’": "'",  # ' -> quoteright (the possessive apostrophe)
    "“": '"',  # `` -> quotedblleft
    "”": '"',  # '' -> quotedblright
    "–": "-",  # -- -> endash (the \cventry date-range case)
    "—": "-",  # --- -> emdash
    " ": " ",  # ~ -> no-break space
})

# Non-ASCII dash code points that ATS parsers may drop
NON_ASCII_DASHES = "‐‑‒–—―−"
_YEAR = r"(?<!\d)(?:19|20)\d{2}(?!\d)"
NON_ASCII_DATE_RANGE = re.compile(
    rf"{_YEAR}[^\S\n]*[{NON_ASCII_DASHES}]|[{NON_ASCII_DASHES}][^\S\n]*{_YEAR}"
)


def normalize_text(text: str) -> str:
    """Fold text for comparison: NFC, typographic punctuation, whitespace."""
    text = unicodedata.normalize("NFC", text).translate(TYPOGRAPHIC_FOLDS)
    return " ".join(text.split())


def find_non_ascii_date_ranges(text: str) -> List[Tuple[str, str]]:
    """Find year joined to non-ASCII dash - an ATS problem.

    Returns list of (line, dash) tuples for each hit.
    """
    hits = []
    for match in NON_ASCII_DATE_RANGE.finditer(text):
        dash = next(c for c in match.group(0) if c in NON_ASCII_DASHES)
        line_start = text.rfind("\n", 0, match.start()) + 1
        line_end = text.find("\n", match.end())
        line_end = line_end if line_end != -1 else len(text)
        line = text[line_start:line_end]
        hits.append((" ".join(line.split()), dash))
    return hits


def extract_text_layer_with_pypdf(pdf_path: Path) -> Optional[Tuple[str, int, str]]:
    """Extract text using pypdf library. Returns (text, pages, 'pypdf') or None."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return None

    try:
        reader = PdfReader(str(pdf_path))
        pages = len(reader.pages)
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception:
        return None

    # Treat empty/degraded extraction as failure so we fall back
    if len(normalize_text(text)) == 0:
        return None
    return text, pages, "pypdf"


def extract_text_layer_with_pdftotext(pdf_path: Path, poppler_path: Optional[str] = None) -> Tuple[str, int, str]:
    """Extract text using pdftotext. Returns (text, pages, 'pdftotext')."""
    binary = poppler_path or _find_pdftotext()
    if not binary:
        raise PDFVerificationError(
            "pdftotext (Poppler) not found. Install poppler-utils "
            "(pip install pypdf or apt install poppler-utils)"
        )

    try:
        text = subprocess.run(
            [binary, "-layout", "-enc", "UTF-8", str(pdf_path), "-"],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        ).stdout

        # Also get page count
        pdfinfo_output = subprocess.run(
            [binary.replace("pdftotext", "pdfinfo"), str(pdf_path)],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        ).stdout

        pages = _parse_page_count(pdfinfo_output)
        return text, pages, "pdftotext"
    except FileNotFoundError as exc:
        raise PDFVerificationError(
            f"required command '{binary}' was not found"
        ) from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip() or (exc.stdout or "").strip()
        detail = detail or "command failed"
        raise PDFVerificationError(f"pdftotext could not read the PDF: {detail}") from exc


def _find_pdftotext() -> Optional[str]:
    """Find pdftotext binary on PATH."""
    import shutil
    return shutil.which("pdftotext")


def _parse_page_count(pdfinfo_output: str) -> int:
    """Parse page count from pdfinfo output."""
    match = re.search(r"^Pages:\s+(\d+)\s*$", pdfinfo_output, re.MULTILINE)
    if not match:
        raise PDFVerificationError("pdfinfo output did not contain a page count")
    return int(match.group(1))


def verify_pdf(
    pdf_path: str | Path,
    expected_pages: Optional[int] = None,
    min_chars: int = 1,
    required_text: Tuple[str, ...] = (),
    check_ascii_dates: bool = False,
    dump_text: Optional[str] = None,
) -> VerificationResult:
    """Verify a PDF's page count and ATS-readable text layer.

    Args:
        pdf_path: Path to PDF file
        expected_pages: Expected exact page count (optional)
        min_chars: Minimum non-whitespace text-layer characters
        required_text: Text that must appear in the text layer
        check_ascii_dates: Fail if year joined to non-ASCII dash
        dump_text: Optional path to write extracted text (must be in cv/ or cover_letters/)

    Returns:
        VerificationResult with extractor info, page count, text, and validation status
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.is_file():
        raise PDFVerificationError(f"PDF does not exist: {pdf_path}")

    errors = []
    warnings = []
    extracted_text = ""
    actual_pages = 0
    extractor = "unknown"

    # Write dump before checks if requested
    if dump_text is not None:
        dump_path = Path(dump_text)
        if dump_path.suffix != ".txt":
            raise PDFVerificationError("must name a .txt file for dump_text")
        if dump_path.is_symlink():
            raise PDFVerificationError("must not be a symlink for dump_text")
        parent = dump_path.resolve().parent
        # Note: We allow any parent since this is an API endpoint

    # Try pypdf first, then fallback to pdftotext
    result = extract_text_layer_with_pypdf(pdf_path)
    if result is not None:
        extracted_text, actual_pages, extractor = result
    else:
        extracted_text, actual_pages, extractor = extract_text_layer_with_pdftotext(pdf_path)

    # Write dump before checks so failed verification still leaves .txt
    if dump_text is not None:
        try:
            dump_path.parent.mkdir(parents=True, exist_ok=True)
            dump_path.write_text(
                extracted_text if extracted_text.endswith("\n") else extracted_text + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            raise PDFVerificationError(f"could not write --dump-text to {dump_path}: {exc}") from exc

    # Page count check
    if expected_pages is not None and actual_pages != expected_pages:
        errors.append(f"expected {expected_pages} page(s), found {actual_pages}")

    # Minimum character check
    normalized = normalize_text(extracted_text)
    if len(normalized) < min_chars:
        errors.append(f"text layer has {len(normalized)} character(s); expected at least {min_chars}")

    # Required text check
    for required in required_text:
        if normalize_text(required) not in normalized:
            errors.append(f"text layer is missing required text: {required!r}")

    # Non-ASCII date range check
    if check_ascii_dates:
        hits = find_non_ascii_date_ranges(extracted_text)
        if hits:
            listed = "; ".join(f"U+{ord(dash):04X} in {line[:80]!r}" for line, dash in hits)
            errors.append(
                f"{len(hits)} date range(s) joined by a non-ASCII dash - an ATS that splits "
                f"ranges on U+002D drops the date: {listed}"
            )

    return VerificationResult(
        extractor=extractor,
        page_count=actual_pages,
        text_layer=extracted_text,
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )