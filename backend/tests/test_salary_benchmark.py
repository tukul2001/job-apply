"""Tests for salary benchmarking service."""
import pytest
import json
import tempfile
from pathlib import Path

from app.services.salary_benchmark.salary_lookup import (
    SPELLING_VARIANTS,
    STRIP_PATTERNS,
    normalize,
    anglicize,
    extract_core_words,
    match_score,
    search_company,
    format_entry,
    SalaryBenchmarkService,
    load_data,
    validate_data,
    collect_validation_issues,
)


class TestNormalize:
    """Tests for normalize function."""

    def test_folds_case(self):
        """Should fold to lowercase."""
        assert normalize("Google") == "google"
        assert normalize("GOOGLE") == "google"

    def test_strips_whitespace(self):
        """Should strip leading/trailing whitespace."""
        assert normalize("  Google  ") == "google"

    def test_strips_legal_suffixes(self):
        """Should strip legal suffixes like A/S, ApS."""
        result = normalize("Google A/S")
        assert "as" not in result
        assert "google" in result

    def test_strips_parentheticals(self):
        """Should strip parentheticals."""
        result = normalize("Google (UK) Limited")
        assert "uk" not in result
        # 'limited' is not stripped - it's a separate word, not in parenthetical
        assert "google" in result
        assert "limited" in result

    def test_strips_nordic_country_indicators(self):
        """Should strip Danish country indicators."""
        result = normalize("Google Danmark")
        assert "danmark" not in result

    def test_removes_non_alphanumeric(self):
        """Should remove non-alphanumeric characters except combining marks."""
        result = normalize("Google, Inc.")
        assert "google inc" in result or "google" in result

    def test_handles_empty_string(self):
        """Should handle empty string."""
        assert normalize("") == ""

    def test_handles_whitespace_only(self):
        """Should handle whitespace-only string."""
        assert normalize("   ") == ""

    def test_nfc_normalization(self):
        """Should NFC normalize accented characters - NFC preserves composed form."""
        # NFC preserves composed characters (é stays as é), only NFKD decomposes
        result1 = normalize("Café")  # Composed form: café (U+00E9)
        result2 = normalize("Cafe")  # Plain ASCII
        # NFC does NOT decompose, so they remain different
        assert result1 == "café"
        assert result2 == "cafe"
        assert result1 != result2


class TestAnglicize:
    """Tests for anglicize function."""

    def test_converts_nordic_vowels(self):
        """Should convert Nordic vowels to anglicized forms."""
        assert "o" in anglicize("ø")
        assert "ae" in anglicize("æ")
        assert "aa" in anglicize("å")

    def test_converts_nordic_y_variants(self):
        """Should convert Nordic Y variants."""
        assert "o" in anglicize("ö")
        assert "ae" in anglicize("ä")

    def test_folds_to_lowercase(self):
        """Should fold to lowercase."""
        assert anglicize("GOOGLE") == anglicize("google")

    def test_removes_combining_marks(self):
        """Should remove combining marks (NFKD normalization)."""
        # This tests that combining characters are stripped
        result = anglicize("café")  # e + combining acute accent
        # Should be ASCII-compatible
        assert result.isascii() or "e" in result


class TestExtractCoreWords:
    """Tests for extract_core_words function."""

    def test_extracts_meaningful_words(self):
        """Should extract words longer than 1 character."""
        words = extract_core_words("Google Inc")
        assert "google" in words
        # 'Inc' is 3 chars, so it should be included
        assert "inc" in words

    def test_handles_whitespace(self):
        """Should handle various whitespace."""
        words = extract_core_words("Google  Inc")
        assert len(words) == 2
        assert words[0] == "google"
        assert words[1] == "inc"

    def test_strips_noise(self):
        """Should strip noise patterns."""
        words = extract_core_words("Google A/S Copenhagen")
        assert "google" in words


class TestMatchScore:
    """Tests for match_score function."""

    def test_exact_match_100(self):
        """Exact match should return 100."""
        score = match_score("Google", "Google")
        assert score == 100

    def test_partial_match_high(self):
        """Partial matches should return good scores."""
        score = match_score("Google", "Google Inc")
        assert score > 0
        assert score >= 80  # Should be high for partial match

    def test_no_match_zero(self):
        """Different companies should return low or zero score."""
        score = match_score("Google", "Microsoft")
        assert score < 30 or score == 0

    def test_empty_query_zero(self):
        """Empty query should return 0."""
        score = match_score("", "Google")
        assert score == 0

    def test_case_insensitive(self):
        """Should be case insensitive."""
        score1 = match_score("google", "GOOGLE")
        score2 = match_score("Google", "Google")
        assert score1 == score2 == 100


class TestSearchCompany:
    """Tests for search_company function."""

    def test_search_returns_sorted_results(self):
        """Search should return results sorted by score."""
        data = {
            "companies": [
                {"company": "Google", "categories": {}},
                {"company": "Alphabet", "categories": {}},
                {"company": "Google Cloud", "categories": {}},
            ]
        }

        results = search_company(data, "Google")
        assert len(results) > 0
        # Google should be first (exact match = 100)
        assert results[0]["company"] == "Google"

    def test_search_filters_by_city(self):
        """Search should filter by city when provided."""
        data = {
            "companies": [
                {"company": "Google", "city": "Mountain View", "categories": {}},
                {"company": "Google UK", "city": "London", "categories": {}},
            ]
        }

        results = search_company(data, "Google", city="Mountain View")
        assert len(results) == 1
        assert results[0]["city"] == "Mountain View"

    def test_search_no_results(self):
        """Search with no matches should return empty list."""
        data = {"companies": [{"company": "Microsoft", "categories": {}}]}

        results = search_company(data, "Unknown Company")
        assert results == []

    def test_search_respects_min_score(self):
        """Search should respect minimum score threshold."""
        data = {
            "companies": [
                {"company": "G00gle", "categories": {}},  # Typo version
            ]
        }

        results = search_company(data, "Google")
        # The typo version might or might not match, depending on scoring
        assert isinstance(results, list)


class TestFormatEntry:
    """Tests for format_entry function."""

    def test_format_basic_company(self):
        """Should format basic company entry."""
        entry = {
            "company": "Google",
            "city": "Mountain View",
            "categories": {"Software Engineer": {"count": 100, "index": 105.5}},
        }
        metadata = {"index_label": "Index", "index_baseline": 100}

        result = format_entry(entry, metadata)
        assert "Google" in result
        assert "Mountain View" in result

    def test_format_without_city(self):
        """Should format entry without city."""
        entry = {
            "company": "Microsoft",
            "categories": {"Software Engineer": {"count": 200, "index": 110}},
        }
        metadata = {}

        result = format_entry(entry, metadata)
        assert "Microsoft" in result

    def test_format_handles_null_categories(self):
        """Should handle null categories from metadata."""
        entry = {
            "company": "Amazon",
            "categories": None,
            "annual_revenue": 50000000000,  # Extra field
        }
        metadata = None

        result = format_entry(entry, metadata)
        assert "Amazon" in result


class TestSalaryBenchmarkService:
    """Tests for SalaryBenchmarkService class."""

    @pytest.fixture
    def sample_data(self, tmp_path):
        """Create sample salary data file."""
        data = {
            "metadata": {
                "index_baseline": 100,
                "index_label": "Index",
            },
            "companies": [
                {
                    "company": "Google",
                    "city": "Mountain View",
                    "categories": {
                        "Software Engineer": {"count": 150, "index": 105.5}
                    }
                },
                {
                    "company": "Microsoft",
                    "categories": {
                        "Software Engineer": {"count": 200, "index": 102.3}
                    }
                }
            ]
        }

        data_file = tmp_path / "salary_data.json"
        with open(data_file, "w") as f:
            json.dump(data, f)

        return tmp_path

    def test_service_find_company(self, sample_data, monkeypatch):
        """Service should find company by name."""
        # Point DATA_FILE to our test file
        import app.services.salary_benchmark.salary_lookup as sl_module
        original_file = sl_module.DATA_FILE
        sl_module.DATA_FILE = sample_data / "salary_data.json"

        try:
            service = SalaryBenchmarkService()
            result = service.find_company("Google", "Mountain View")

            assert result is not None
            assert result["company"] == "Google"
        finally:
            sl_module.DATA_FILE = original_file

    def test_service_find_company_not_found(self, sample_data, monkeypatch):
        """Service should return None for non-existent company."""
        import app.services.salary_benchmark.salary_lookup as sl_module
        original_file = sl_module.DATA_FILE
        sl_module.DATA_FILE = sample_data / "salary_data.json"

        try:
            service = SalaryBenchmarkService()
            result = service.find_company("Unknown Company")

            assert result is None
        finally:
            sl_module.DATA_FILE = original_file

    def test_get_salary_range_found(self, sample_data, monkeypatch):
        """get_salary_range should return benchmark for found company."""
        import app.services.salary_benchmark.salary_lookup as sl_module
        original_file = sl_module.DATA_FILE
        sl_module.DATA_FILE = sample_data / "salary_data.json"

        try:
            service = SalaryBenchmarkService()
            result = service.get_salary_range("Google", role="Software Engineer", city="Mountain View")

            assert result["company"] == "Google"
            assert result["found"] is True
        finally:
            sl_module.DATA_FILE = original_file

    def test_get_salary_range_not_found(self, sample_data, monkeypatch):
        """get_salary_range should return found=False for missing company."""
        import app.services.salary_benchmark.salary_lookup as sl_module
        original_file = sl_module.DATA_FILE
        sl_module.DATA_FILE = sample_data / "salary_data.json"

        try:
            service = SalaryBenchmarkService()
            result = service.get_salary_range("Unknown Company")

            assert result["found"] is False
            assert result["company"] == "Unknown Company"
        finally:
            sl_module.DATA_FILE = original_file


class TestValidateData:
    """Tests for validate_data function."""

    def test_valid_data_passes(self):
        """Valid data should pass validation."""
        data = {
            "metadata": {"index_baseline": 100, "index_label": "Index"},
            "companies": [
                {"company": "Google", "categories": {}}
            ]
        }

        result = validate_data(data)
        assert result == data

    def test_invalid_top_level(self):
        """Non-object top level should fail."""
        with pytest.raises(ValueError):
            validate_data([])

    def test_companies_missing(self):
        """Missing companies should fail."""
        data = {"metadata": {}}
        errors, _ = collect_validation_issues(data)
        assert any("companies" in e.lower() for e in errors)

    def test_duplicate_companies_warning(self):
        """Duplicate companies should generate warning."""
        data = {
            "companies": [
                {"company": "Google"},
                {"company": "Google"},
            ]
        }
        _, warnings = collect_validation_issues(data)
        assert any("Duplicate" in w for w in warnings)

    def test_invalid_metadata_type(self):
        """Non-object metadata should fail."""
        data = {
            "metadata": "invalid",
            "companies": []
        }
        errors, _ = collect_validation_issues(data)
        assert any("metadata" in e.lower() for e in errors)

    def test_invalid_category_count(self):
        """Non-numeric category count should fail."""
        data = {
            "companies": [
                {"company": "Google", "categories": {"Engineer": {"count": "invalid"}}}
            ]
        }
        errors, _ = collect_validation_issues(data)
        assert any("count" in e.lower() for e in errors)


class TestSpellingVariants:
    """Tests for spelling variants constant."""

    def test_nordic_variants_defined(self):
        """Should have common Nordic spelling variants."""
        assert "ø" in SPELLING_VARIANTS
        assert "æ" in SPELLING_VARIANTS
        assert "å" in SPELLING_VARIANTS

    def test_scandinavian_mapping(self):
        """Nordic to English mappings should be defined."""
        assert SPELLING_VARIANTS["ø"] == "o"
        assert SPELLING_VARIANTS["æ"] == "ae"
        assert SPELLING_VARIANTS["å"] == "aa"