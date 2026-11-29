"""PDF layout verification for ATS compliance.

Measures PDF page layout issues that affect ATS parsing:
- Orphaned entries (job entries split across pages)
- Internal holes (large blank spaces mid-page)
- Pages ending early
- Thin final pages
- Footer collision (body text in page-number band)

Ported from ai-job-search/tools/verify_layout.py
"""
from __future__ import annotations

import subprocess
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List, Tuple


# Thresholds calibrated for moderncv/cover.cls geometry
GAP_LIMIT_PT = 100.0  # Gap larger than this is a hole
BOTTOM_LIMIT_FRACTION = 0.25  # Bottom whitespace on non-final page
LAST_PAGE_THIN_FRACTION = 0.35  # Final page emptiness threshold
FOOTER_BAND_PT = 90.0  # Page-number footer band height
INDENT_PT = 8.0  # Bullet/continuation indent threshold
SAME_PRINTED_LINE_PT = 3.0  # Lines part of same printed line
SET_IN_LIMIT_PT = 60.0  # Text start limit for body
HEADING_HEIGHT_RATIO = 1.25  # Line height ratio for heading detection

# Regex patterns for Poppler bbox output
PAGE_RE = re.compile(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', re.S)
WORD_RE = re.compile(
    r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">([^<]*)</word>'
)
TEXT_RE = re.compile(r"\w")

# Glyphs that label a list item
LIST_MARKERS = frozenset("•‣▪●·")


@dataclass
class Line:
    """A line of text in PDF space."""
    top: float
    bottom: float
    left: float
    height: float
    text: str
    text_left: Optional[float] = None

    @property
    def text_x(self) -> float:
        return self.left if self.text_left is None else self.text_left


class Page:
    """A PDF page with layout information."""

    def __init__(self, height: float, lines: List[Line]):
        self.height = height
        self.lines = sorted(lines, key=lambda l: l.top)

    @property
    def body(self) -> List[Line]:
        """Body text lines (below footer band)."""
        cutoff = self.height - FOOTER_BAND_PT
        return [l for l in self.lines if l.top < cutoff]

    @property
    def empty(self) -> bool:
        return not self.body

    @property
    def bottom_space(self) -> float:
        return self.height - max(l.bottom for l in self.body) if self.body else self.height

    @property
    def left_edge(self) -> float:
        return min(l.left for l in self.body) if self.body else 0.0

    @property
    def body_median_height(self) -> float:
        heights = sorted(l.height for l in self.body)
        return heights[len(heights) // 2] if heights else 0.0

    @property
    def footer_crowded(self) -> bool:
        """True if footer band contains more than just page number."""
        band = self.height - FOOTER_BAND_PT
        return len({round(l.top, 1) for l in self.lines if l.top >= band}) > 1

    def is_indented(self, line: Line) -> bool:
        return line.left > self.left_edge + INDENT_PT

    def is_heading(self, line: Line) -> bool:
        median = self.body_median_height
        return bool(median) and line.height > median * HEADING_HEIGHT_RATIO

    def largest_gap(self) -> Tuple[float, float]:
        """Largest top-to-top distance between body lines, and where it starts."""
        tops = sorted({round(l.top, 1) for l in self.body})
        if len(tops) < 2:
            return (0.0, 0.0)
        return max((tops[i + 1] - tops[i], tops[i]) for i in range(len(tops) - 1))


def find_pdftotext() -> Optional[str]:
    """Find a pdftotext binary that supports -bbox flag (Poppler)."""
    candidates: List[str] = []
    seen: set = set()

    # Use PATH environment variable directly since shutil.get_exec_path() doesn't exist in Python 3.12+
    import os
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        candidate = shutil.which("pdftotext", path=entry)
        if candidate and candidate not in seen:
            seen.add(candidate)
            candidates.append(candidate)

    if not candidates:
        return None

    for candidate in candidates:
        try:
            res = subprocess.run(
                [candidate, "-h"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            output = (res.stdout or "") + (res.stderr or "")
            if "-bbox" in output:
                return candidate
        except (subprocess.SubprocessError, OSError):
            continue

    return candidates[0] if candidates else None


def text_start(words: List[Tuple[float, float, float, str]]) -> Optional[float]:
    """xMin of the first word after leading LIST_MARKERS words."""
    lead = 0
    while lead < len(words) and words[lead][3] and set(words[lead][3]) <= LIST_MARKERS:
        lead += 1
    return words[lead][0] if 0 < lead < len(words) else None


def printed_text_x(lines: List[Line]) -> Optional[float]:
    """Where the text of one printed line starts, from the bbox lines that make it up."""
    xs = [l.text_x for l in lines if TEXT_RE.search(l.text)]
    return min(xs) if xs else None


def parse_pdf(path: Path) -> List[Page]:
    """Parse PDF using pdftotext -bbox and return list of Page objects."""
    binary = find_pdftotext()
    if not binary:
        raise RuntimeError("pdftotext (Poppler) not found; install poppler-utils")

    try:
        out = subprocess.run(
            [binary, "-bbox", "-enc", "UTF-8", str(path), "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        ).stdout
    except subprocess.CalledProcessError as exc:
        stderr_lines = (exc.stderr or "").strip().splitlines()
        detail = stderr_lines[0] if stderr_lines else f"exit {exc.returncode}"
        raise RuntimeError(
            f"pdftotext could not produce bounding boxes for {path} ({detail})"
        ) from exc

    pages = []
    for _w, h, body in PAGE_RE.findall(out):
        buckets: dict[float, List[Tuple[float, float, float, str]]] = {}
        for x_min, y_min, y_max, text in WORD_RE.findall(body):
            key = round(float(y_min), 0)
            buckets.setdefault(key, []).append((float(x_min), float(y_min), float(y_max), text))

        lines = [
            Line(
                top=min(w[1] for w in words),
                bottom=max(w[2] for w in words),
                left=min(w[0] for w in words),
                height=max(w[2] - w[1] for w in words),
                text=" ".join(w[3] for w in sorted(words)),
                text_left=text_start(sorted(words)),
            )
            for words in buckets.values()
        ]
        pages.append(Page(float(h), lines))

    return pages


def find_orphans(pages: List[Page]) -> List[str]:
    """Find orphaned entries (headers at page break with bullets on next page)."""
    problems = []
    body_lines = [l for p in pages for l in p.body]
    if not body_lines:
        return problems
    doc_left = min(l.left for l in body_lines)

    def indented(line: Line) -> bool:
        return line.left > doc_left + INDENT_PT

    for i in range(len(pages) - 1):
        here, nxt = pages[i], pages[i + 1]
        if here.empty or nxt.empty:
            continue
        last, first = here.body[-1], nxt.body[0]

        if here.is_heading(last):
            problems.append(
                f"p{i + 1} ends on the section heading {last.text.strip()!r} with its content "
                f"on p{i + 2}. Shorten the entry that follows it, or let the heading and its "
                "first entry move to the next page together"
            )
            continue

        tail = [l for l in here.body if l.top >= last.top - SAME_PRINTED_LINE_PT]
        last_x = printed_text_x(tail)
        if last_x is None:
            if not indented(last) and indented(first):
                problems.append(
                    f"p{i + 1} ends on a lone list marker whose text continues on p{i + 2} "
                    f"({first.text.strip()[:60]!r}): a bullet is split across the page break. "
                    "Shorten the preceding content so the whole item fits on one page"
                )
            continue

        opener = next(
            (l for l in nxt.body
             if TEXT_RE.search(l.text) and l.text_x <= doc_left + SET_IN_LIMIT_PT),
            None,
        )
        if opener is None:
            continue

        head = [l for l in nxt.body if abs(l.top - opener.top) <= SAME_PRINTED_LINE_PT]
        next_x = printed_text_x(head)
        if next_x is not None and next_x > last_x + INDENT_PT:
            shown = max((l for l in tail if TEXT_RE.search(l.text)), key=lambda l: len(l.text))
            problems.append(
                f"p{i + 1} ends on {shown.text.strip()[:60]!r} while the text on p{i + 2} "
                f"starts further in ({opener.text.strip()[:60]!r}): an entry header is "
                "orphaned from its bullets. Add \\needspace before that \\cventry, "
                "or shorten it"
            )

    return problems


def verify_layout(path: Path | str) -> Tuple[List[str], str]:
    """Verify PDF layout and return list of problems and text output.

    Args:
        path: Path to PDF file

    Returns:
        Tuple of (problems list, text output)
    """
    path = Path(path)
    try:
        pages = parse_pdf(path)
    except RuntimeError as exc:
        return [], f"skipped: {exc}"

    problems = []
    print(f"{path}: {len(pages)} page(s)")

    for i, page in enumerate(pages, 1):
        if page.empty:
            problems.append(f"p{i} contains no text")
            print(f"  p{i}: EMPTY")
            continue

        gap, gap_y = page.largest_gap()
        share = page.bottom_space / page.height
        print(
            f"  p{i}: text y {page.body[0].top:.0f}..{page.body[-1].bottom:.0f} "
            f"of {page.height:.0f}pt | bottom {page.bottom_space:.0f}pt ({share * 100:.0f}%) "
            f"| largest gap {gap:.0f}pt at y{gap_y:.0f}"
        )

        if gap > GAP_LIMIT_PT:
            problems.append(
                f"p{i} has a {gap:.0f}pt hole at y{gap_y:.0f} (~{gap / 14:.0f} blank lines). "
                "A moderncv \\cventry is an unbreakable tabular: shorten the entry that "
                "follows the hole so it fits, or move a shorter section above it"
            )
        if i < len(pages) and share > BOTTOM_LIMIT_FRACTION:
            problems.append(
                f"p{i} ends {page.bottom_space:.0f}pt ({share * 100:.0f}%) early although "
                "more pages follow, which reads as a broken page break"
            )
        if page.footer_crowded:
            problems.append(
                f"p{i} has body text inside the bottom margin band, colliding with the "
                "footer; stop stretching the page with \\enlargethispage and cut content"
            )
        if i == len(pages) > 1 and share > LAST_PAGE_THIN_FRACTION:
            problems.append(
                f"p{i} is the last page and {share * 100:.0f}% empty, which reads as an "
                "unfinished document; restore the highest-relevance content previously cut"
            )

    problems.extend(find_orphans(pages))
    return problems, "layout: clean" if not problems else "layout problems found"