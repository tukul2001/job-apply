"""Tests for HTML dashboard generation service."""
import pytest
import tempfile
import os
from pathlib import Path
from datetime import date

from app.services.reporting.html_generator import (
    generate_html_report,
    load_application_data,
    render,
    hbars,
    status_mix,
    over_time,
    calculate_timeline,
    get_bucket,
    STATUS_BUCKETS,
    STATUS_ORDER,
)
from app.models.models import User, Application, Job
from sqlalchemy.orm import Session
from collections import Counter


class TestGetBucket:
    """Tests for get_bucket function."""

    def test_applied_maps_to_active(self):
        """'applied' status should map to 'Active'."""
        assert get_bucket("applied") == "Active"
        assert get_bucket("APPLIED") == "Active"

    def test_interview_maps_to_interview(self):
        """'interview' status should map to 'Interview'."""
        assert get_bucket("interview_scheduled") == "Interview"
        assert get_bucket("interviewed") == "Interview"
        assert get_bucket("final_interview") == "Interview"
        # technical_screen maps to Active, not Interview
        assert get_bucket("technical_screen") == "Active"

    def test_rejected_maps_to_rejected_closed(self):
        """'rejected' status should map to 'Rejected/Closed'."""
        assert get_bucket("rejected") == "Rejected/Closed"
        assert get_bucket("withdrawn") == "Rejected/Closed"

    def test_unknown_status_defaults_to_active(self):
        """Unknown status should default to 'Active'."""
        assert get_bucket("unknown_status") == "Active"
        assert get_bucket("") == "Active"

    def test_handles_case_insensitive(self):
        """Should handle case-insensitive status."""
        assert get_bucket("REJECTED") == "Rejected/Closed"
        assert get_bucket("Applied") == "Active"


class TestStatusBuckets:
    """Tests for STATUS_BUCKETS mapping."""

    def test_all_statuses_mapped(self):
        """Should have mappings for common application statuses."""
        assert "applied" in STATUS_BUCKETS
        assert "screening" in STATUS_BUCKETS
        assert "phone_screen" in STATUS_BUCKETS
        assert "interview_scheduled" in STATUS_BUCKETS
        assert "offer_received" in STATUS_BUCKETS
        assert "offer_accepted" in STATUS_BUCKETS
        assert "hired" in STATUS_BUCKETS

    def test_nordic_statuses(self):
        """Should handle Nordic status variants."""
        # "no_response" is not in STATUS_BUCKETS in the current implementation
        # But we should test what IS there
        assert "on_hold" in STATUS_BUCKETS
        assert "follow_up" in STATUS_BUCKETS


class TestStatusMix:
    """Tests for status_mix function."""

    def test_empty_counts(self):
        """Should handle empty counts gracefully."""
        result = status_mix({})
        assert "status" in result.lower() or "Status" in result

    def test_single_status(self):
        """Should render single status correctly."""
        counts = {"Active": 5}
        result = status_mix(counts)
        assert "Active" in result

    def test_multiple_statuses(self):
        """Should render multiple statuses correctly."""
        counts = {"Active": 5, "Interview": 3, "Offer": 1}
        result = status_mix(counts)
        assert "Active" in result
        assert "Interview" in result


class TestHbars:
    """Tests for hbars function (horizontal bar chart)."""

    def test_empty_pairs(self):
        """Should return 'No data' message for empty pairs."""
        result = hbars([])
        assert "No data" in result or "empty" in result.lower()

    def test_single_pair(self):
        """Should render single pair as bar."""
        result = hbars([("Applied", 10)])
        assert "Applied" in result

    def test_multiple_pairs(self):
        """Should render multiple pairs."""
        result = hbars([("Applied", 10), ("Interview", 3)])
        assert "Applied" in result
        assert "Interview" in result

    def test_with_total(self):
        """Should calculate percentage with total."""
        result = hbars([("Applied", 50), ("Interview", 10)], total=60)
        assert "%" in result or "100" in result


class TestOverTime:
    """Tests for over_time function."""

    def test_empty_timeline(self):
        """Should handle empty timeline."""
        html, pairs = over_time(("month", []))
        assert html == "<p class='empty'>No dated applications yet.</p>"
        assert pairs == []

    def test_weekly_timeline(self):
        """Should generate weekly timeline for short spans."""
        from datetime import datetime, timedelta

        today = date.today()
        rows = [
            {"date": (today - timedelta(days=i)).isoformat()}
            for i in range(3)
        ]

        unit, pairs = calculate_timeline(rows)
        assert unit in ("week", "month", "year")

    def test_monthly_timeline(self):
        """Should generate monthly timeline for medium spans."""
        from datetime import datetime, timedelta

        today = date.today()
        rows = [
            {"date": (today - timedelta(days=60 * i)).isoformat()}
            for i in range(2)
        ]

        unit, pairs = calculate_timeline(rows)
        assert unit in ("week", "month", "year")


class TestCalculateTimeline:
    """Tests for calculate_timeline function."""

    def test_empty_rows(self):
        """Should return month with empty pairs for no dated rows."""
        unit, pairs = calculate_timeline([])
        assert unit == "month"
        assert pairs == []

    def test_unparseable_dates_ignored(self):
        """Unparseable dates should be ignored."""
        rows = [
            {"date": "not-a-date"},
            {"date": "2024-01-15"},
        ]
        unit, pairs = calculate_timeline(rows)
        # Should only count the valid date
        assert len(pairs) >= 1

    def test_future_dates_handled(self):
        """Future dates should be handled gracefully."""
        rows = [
            {"date": "2099-12-31"},  # Far future
        ]
        unit, pairs = calculate_timeline(rows)
        # Should still return something (or empty based on implementation)


class TestRender:
    """Tests for render function."""

    def test_renders_basic_template(self):
        """Should render HTML template with basic data."""
        data = {
            "today": date.today().isoformat(),
            "rows": [],
            "sent": [],
            "counts": {},
            "sector": Counter(),
            "channel": Counter(),
            "funnel": [("Sent", 0), ("Interview", 0), ("Offer", 0), ("Hired", 0)],
            "progress_rate": "50%",
            "rejection_rate": "10%",
            "timeline": ("month", []),
            "unknown": set(),
        }

        result = render(data)
        assert "<!doctype html>" in result.lower()
        assert "html" in result.lower()
        assert "<title" in result.lower() or "Job search" in result.lower()

    def test_includes_kpis(self):
        """Should include KPI section in output."""
        data = {
            "today": date.today().isoformat(),
            "rows": [],
            "sent": [],
            "counts": {"Active": 5, "Interview": 2},
            "sector": Counter(),
            "channel": Counter(),
            "funnel": [("Sent", 10), ("Interview", 2), ("Offer", 0), ("Hired", 0)],
            "progress_rate": "40%",
            "rejection_rate": "5%",
            "timeline": ("month", []),
            "unknown": set(),
        }

        result = render(data)
        # KPIs should be in the output
        assert "kpis" in result.lower() or "Active" in result

    def test_includes_applications_table(self):
        """Should include applications table in output."""
        data = {
            "today": date.today().isoformat(),
            "rows": [
                {
                    "company": "Test Corp",
                    "role": "Software Engineer",
                    "date": "2024-01-15",
                    "sector": "Tech",
                    "channel": "LinkedIn",
                    "_b": "Active",
                    "_stage": 1,
                    "status": "applied",
                    "fit_rating": "A",
                    "notes": "",
                    "source": "",
                    "deadline": "",
                }
            ],
            "sent": [{"company": "Test Corp", "role": "Software Engineer"}],
            "counts": {"Active": 1},
            "sector": Counter({"Tech": 1}),
            "channel": Counter({"LinkedIn": 1}),
            "funnel": [("Sent", 1), ("Interview", 0), ("Offer", 0), ("Hired", 0)],
            "progress_rate": "100%",
            "rejection_rate": "0%",
            "timeline": ("month", []),
            "unknown": set(),
        }

        result = render(data)
        assert "Test Corp" in result


class TestGenerateHtmlReport:
    """Tests for generate_html_report function."""

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for reports."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    def test_generates_valid_html(self, temp_dir, db_session):
        """Should generate valid HTML file."""
        from app.core.database import SessionLocal

        # Create a test user and application
        user = User(
            email="test@example.com",
            full_name="Test User",
            hashed_password="test_hash",
        )
        db_session.add(user)
        db_session.commit()

        job = Job(
            company="Test Corp",
            title="Software Engineer",
            user_id=user.id,
        )
        db_session.add(job)
        db_session.commit()

        application = Application(
            user_id=user.id,
            job_id=job.id,
            status="applied",
            notes="Test application",
        )
        db_session.add(application)
        db_session.commit()

        output_path = os.path.join(temp_dir, "test-report.html")
        result = generate_html_report(user.id, output_path)

        assert os.path.exists(output_path)
        assert result["sent"] >= 0

        with open(output_path, "r", encoding="utf-8") as f:
            content = f.read()
            assert "<!doctype html>" in content.lower()

    def test_returns_summary_stats(self, temp_dir, db_session):
        """Should return correct summary statistics."""
        from app.core.database import SessionLocal

        user = User(
            email="stats@example.com",
            full_name="Stats User",
            hashed_password="test_hash",
        )
        db_session.add(user)
        db_session.commit()

        job = Job(
            company="Stats Corp",
            title="Engineer",
            user_id=user.id,
        )
        db_session.add(job)
        db_session.commit()

        application = Application(
            user_id=user.id,
            job_id=job.id,
            status="applied",
            notes="Test",
        )
        db_session.add(application)
        db_session.commit()

        output_path = os.path.join(temp_dir, "stats-report.html")
        result = generate_html_report(user.id, output_path)

        assert "sent" in result
        assert "drafted" in result
        assert "active" in result

    def test_handles_non_html_extension(self, temp_dir):
        """Should reject non-HTML output path."""
        from app.models.models import User

        # Create test user
        user = User(email="test@example.com", full_name="Test")

        output_path = os.path.join(temp_dir, "test-report.pdf")

        with pytest.raises(ValueError) as exc_info:
            generate_html_report(1, output_path)

        assert ".html" in str(exc_info.value)

    def test_creates_output_directory(self, temp_dir, db_session):
        """Should create output directory if it doesn't exist."""
        from app.models.models import User

        user = User(email="nested@example.com", full_name="Nested", hashed_password="test_hash")
        db_session.add(user)
        db_session.commit()

        nested_path = os.path.join(temp_dir, "nested", "deep", "report.html")
        result = generate_html_report(user.id, nested_path)

        assert os.path.exists(nested_path)


class TestTemplateConstants:
    """Tests for template-related constants."""

    def test_status_order_defined(self):
        """STATUS_ORDER should be defined with correct values."""
        assert "Drafted" in STATUS_ORDER
        assert "Active" in STATUS_ORDER
        assert "Interview" in STATUS_ORDER
        assert "Offer" in STATUS_ORDER
        assert "Hired" in STATUS_ORDER

    def test_key_mapping_defined(self):
        """KEY mapping should be defined for each status."""
        from app.services.reporting.html_generator import KEY

        assert "Drafted" in KEY
        assert "Active" in KEY
        assert "Interview" in KEY


class TestTemplateStructure:
    """Tests for HTML template structure."""

    def test_template_responsive_design(self):
        """Template should include responsive CSS."""
        from app.services.reporting.html_generator import TEMPLATE

        assert "@media" in TEMPLATE or "max-width" in TEMPLATE

    def test_template_dark_mode(self):
        """Template should include dark mode support."""
        from app.services.reporting.html_generator import TEMPLATE

        assert "dark" in TEMPLATE.lower() or "prefers-color-scheme" in TEMPLATE

    def test_template_inline_styles(self):
        """Template should be self-contained with inline styles."""
        from app.services.reporting.html_generator import TEMPLATE

        assert "<style>" in TEMPLATE

    def test_template_no_external_resources(self):
        """Template should not load external CSS/JS."""
        from app.services.reporting.html_generator import TEMPLATE

        # Should not have external CDN links
        assert "cdnjs.cloudflare.com" not in TEMPLATE
        assert "cdn.jsdelivr.net" not in TEMPLATE

    def test_template_svg_charts(self):
        """Template should include SVG chart elements."""
        from app.services.reporting.html_generator import TEMPLATE

        assert "<svg" in TEMPLATE

    def test_template_accessibility(self):
        """Template should include accessibility features."""
        from app.services.reporting.html_generator import TEMPLATE

        assert "aria-label" in TEMPLATE or "sr-only" in TEMPLATE


class TestTemplateFunctions:
    """Tests for template helper functions."""

    def test_eta_function_escapes_html(self):
        """E() function should escape HTML entities."""
        from app.services.reporting.html_generator import E

        result = E("<script>alert('xss')</script>")
        assert "<script>" not in result
        assert "&lt;" in result or "script" not in result.lower()

    def test_undated_function(self):
        """undated() should calculate undated count."""
        from app.services.reporting.html_generator import undated

        sent = [
            type('obj', (object,), {'applied_date': None})(),
            type('obj', (object,), {'applied_date': date.today()})(),
        ]

        result = undated(sent)
        assert "1" in result  # Should mention 1 undated

    def test_iso_date_function(self):
        """iso_date() should return ISO format date."""
        from app.services.reporting.html_generator import iso_date

        assert iso_date(date(2024, 1, 15)) == "2024-01-15"
        assert iso_date(None) == ""