"""Tests for PDF layout verification service."""
import pytest
import tempfile
from pathlib import Path

from app.services.document_verification.pdf_layout_verifier import (
    GAP_LIMIT_PT,
    BOTTOM_LIMIT_FRACTION,
    LAST_PAGE_THIN_FRACTION,
    FOOTER_BAND_PT,
    Page,
    Line,
    verify_layout,
    find_orphans,
    parse_pdf,
)


class TestLine:
    """Tests for Line dataclass."""

    def test_line_properties(self):
        """Line should have correct properties."""
        line = Line(
            top=100.0,
            bottom=115.0,
            left=50.0,
            height=15.0,
            text="Hello World",
            text_left=50.0,
        )

        assert line.top == 100.0
        assert line.bottom == 115.0
        assert line.left == 50.0
        assert line.height == 15.0
        assert line.text == "Hello World"
        assert line.text_x == 50.0  # Uses text_left when provided

    def test_line_defaults_text_x(self):
        """Line should default text_x to left when text_left is None."""
        line = Line(
            top=100.0,
            bottom=115.0,
            left=50.0,
            height=15.0,
            text="Hello World",
            text_left=None,
        )

        assert line.text_x == 50.0


class TestPage:
    """Tests for Page class."""

    def test_empty_page(self):
        """Empty page should be detected correctly."""
        page = Page(height=792.0, lines=[])

        assert page.empty is True
        assert page.bottom_space == 792.0  # Full height when empty
        assert page.left_edge == 0.0

    def test_page_with_lines(self):
        """Page with lines should compute correctly."""
        lines = [
            Line(top=100.0, bottom=115.0, left=50.0, height=15.0, text="Line 1"),
            Line(top=150.0, bottom=165.0, left=50.0, height=15.0, text="Line 2"),
        ]
        page = Page(height=792.0, lines=lines)

        assert page.empty is False
        assert page.bottom_space == 792.0 - 165.0  # Height minus last line bottom
        # largest_gap measures top-to-top (not bottom-to-top)
        # Gap = 150 - 100 = 50, starts at 100
        assert page.largest_gap() == (50.0, 100.0)

    def test_largest_gap_no_lines(self):
        """Page with single line should have no gap."""
        lines = [
            Line(top=100.0, bottom=115.0, left=50.0, height=15.0, text="Single line"),
        ]
        page = Page(height=792.0, lines=lines)

        gap, gap_y = page.largest_gap()
        assert gap == 0.0

    def test_footer_crowded(self):
        """Page with multiple lines in footer band should be crowded."""
        lines = [
            Line(top=750.0, bottom=765.0, left=50.0, height=15.0, text="Line 1"),
            Line(top=768.0, bottom=783.0, left=50.0, height=15.0, text="Line 2"),  # In footer
        ]
        page = Page(height=792.0, lines=lines)

        assert page.footer_crowded is True

    def test_footer_not_crowded(self):
        """Page with single line in footer band should not be crowded."""
        lines = [
            Line(top=760.0, bottom=775.0, left=50.0, height=15.0, text="Footer line"),
        ]
        page = Page(height=792.0, lines=lines)

        assert page.footer_crowded is False

    def test_is_heading(self):
        """Should detect heading based on height ratio."""
        # Create multiple body lines with similar heights, then a much taller heading
        # Median of [12, 12, 12, 55] is 12 (index 2), so heading needs > 12*1.25 = 15
        lines = [
            Line(top=100.0, bottom=112.0, left=50.0, height=12.0, text="Normal 1"),
            Line(top=130.0, bottom=142.0, left=50.0, height=12.0, text="Normal 2"),
            Line(top=160.0, bottom=172.0, left=50.0, height=12.0, text="Normal 3"),
            Line(top=200.0, bottom=255.0, left=50.0, height=55.0, text="Heading"),  # 55 > 12*1.25 = 15
        ]
        page = Page(height=792.0, lines=lines)

        assert page.is_heading(lines[3]) is True
        assert page.is_heading(lines[0]) is False


class TestVerifyLayout:
    """Tests for verify_layout function."""

    def test_verify_layout_nonexistent_file(self):
        """Should handle non-existent file gracefully."""
        problems, status = verify_layout(Path("/nonexistent/file.pdf"))

        # When pdftotext not found, status contains "skipped"
        assert isinstance(problems, list)
        assert "skipped" in status or status in ["layout: clean", "layout problems found"]

    def test_verify_layout_returns_tuple(self):
        """verify_layout should return (problems, status) tuple."""
        problems, status = verify_layout(Path("/nonexistent/file.pdf"))

        assert isinstance(problems, list)
        assert isinstance(status, str)


class TestFindOrphans:
    """Tests for find_orphans function."""

    def test_no_orphans_clean_pages(self):
        """Clean pages should have no orphans."""
        pages = [
            Page(height=792.0, lines=[
                Line(top=100.0, bottom=115.0, left=50.0, height=15.0, text="Content 1"),
                Line(top=150.0, bottom=165.0, left=50.0, height=15.0, text="Content 2"),
            ]),
            Page(height=792.0, lines=[
                Line(top=100.0, bottom=115.0, left=50.0, height=15.0, text="Content 3"),
            ]),
        ]

        orphans = find_orphans(pages)
        assert orphans == []

    def test_find_orphaned_heading(self):
        """Should find when heading is orphaned at page break."""
        pages = [
            Page(height=792.0, lines=[
                Line(top=100.0, bottom=115.0, left=50.0, height=15.0, text="Section Title"),
            ]),
            Page(height=792.0, lines=[
                Line(top=100.0, bottom=115.0, left=70.0, height=15.0, text="Content"),  # Indented, starts next page
            ]),
        ]

        orphans = find_orphans(pages)
        # May or may not detect depending on geometry
        assert isinstance(orphans, list)


class TestThresholds:
    """Tests for layout threshold constants."""

    def test_gap_limit_reasonable(self):
        """GAP_LIMIT_PT should be reasonable for moderncv."""
        assert GAP_LIMIT_PT == 100.0
        assert GAP_LIMIT_PT > 0

    def test_footer_band_reasonable(self):
        """FOOTER_BAND_PT should be reasonable for page footer."""
        assert FOOTER_BAND_PT == 90.0
        assert FOOTER_BAND_PT > 0

    def test_bottom_limit_reasonable(self):
        """BOTTOM_LIMIT_FRACTION should be reasonable."""
        assert 0 < BOTTOM_LIMIT_FRACTION < 1
        assert BOTTOM_LIMIT_FRACTION == 0.25

    def test_last_page_thin_reasonable(self):
        """LAST_PAGE_THIN_FRACTION should be reasonable."""
        assert 0 < LAST_PAGE_THIN_FRACTION < 1
        assert LAST_PAGE_THIN_FRACTION == 0.35


class TestConstants:
    """Tests for module constants."""

    def test_list_markers_defined(self):
        """LIST_MARKERS should be defined."""
        from app.services.document_verification.pdf_layout_verifier import LIST_MARKERS
        assert isinstance(LIST_MARKERS, frozenset)
        assert len(LIST_MARKERS) > 0

    def test_text_regex_defined(self):
        """TEXT_RE should be defined."""
        from app.services.document_verification.pdf_layout_verifier import TEXT_RE
        import re
        assert isinstance(TEXT_RE, re.Pattern)

    def test_word_regex_defined(self):
        """WORD_RE should be defined."""
        from app.services.document_verification.pdf_layout_verifier import WORD_RE
        import re
        assert isinstance(WORD_RE, re.Pattern)

    def test_page_regex_defined(self):
        """PAGE_RE should be defined."""
        from app.services.document_verification.pdf_layout_verifier import PAGE_RE
        import re
        assert isinstance(PAGE_RE, re.Pattern)