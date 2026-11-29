"""Salary benchmarking API endpoints for job evaluation."""
from typing import Optional

from fastapi import APIRouter, Query, HTTPException

from app.services.salary_benchmark import (
    search_company,
    format_entry,
    load_data,
    SalaryBenchmarkService,
    get_salary_benchmark_service,
)

router = APIRouter(prefix="/salary-benchmark", tags=["salary-benchmark"])


@router.get("/company/{company_name}")
async def lookup_company(
    company_name: str,
    city: Optional[str] = Query(None, description="Optional city filter"),
    json: bool = Query(False, description="Return as JSON"),
):
    """Look up salary benchmark for a company.

    Uses fuzzy matching to find companies, supporting:
    - Partial name matches
    - Nordic spelling variants
    - Legal suffixes (A/S, ApS, etc.)

    Example: GET /salary-benchmark/company/Google?city=Mountain%20View
    """
    try:
        service = get_salary_benchmark_service()
        results = search_company(service._data, company_name, city)

        if not results:
            return {
                "company": company_name,
                "found": False,
                "message": "No matching company found in benchmark data",
            }

        if json:
            metadata = service._metadata
            return {
                "company": company_name,
                "found": True,
                "results": [format_entry(r, metadata) for r in results[:5]],  # Top 5 matches
            }

        metadata = service._metadata
        return {
            "company": company_name,
            "found": True,
            "matches": len(results),
            "top_result": format_entry(results[0], metadata) if results else None,
        }
    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="Salary benchmark data not configured. Add salary_data.json file."
        )


@router.get("/benchmark")
async def get_salary_benchmark(
    company: str,
    role: Optional[str] = Query(None, description="Optional role to look up specific category"),
    city: Optional[str] = Query(None, description="Optional city filter"),
):
    """Get salary benchmark for a company and optional role.

    Returns benchmark index that can be used for relative salary comparison.
    """
    try:
        service = get_salary_benchmark_service()
        benchmark = service.get_salary_range(company, role, city)

        if not benchmark["found"]:
            return {
                "company": company,
                "found": False,
                "message": "Company not found in benchmark data",
            }

        return benchmark
    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="Salary benchmark data not configured. Add salary_data.json file."
        )


@router.get("/validate")
async def validate_benchmark_data():
    """Validate the salary benchmark data file."""
    try:
        data = load_data()
        company_count = len(data.get("companies", []))
        metadata = data.get("metadata", {})

        return {
            "valid": True,
            "company_count": company_count,
            "metadata": metadata,
            "error": None,
        }
    except FileNotFoundError:
        return {
            "valid": False,
            "company_count": 0,
            "metadata": None,
            "error": "salary_data.json not found - create the file with company benchmarks",
        }
    except Exception as e:
        return {
            "valid": False,
            "company_count": 0,
            "metadata": None,
            "error": str(e),
        }


@router.get("/search-companies")
async def search_companies(
    query: str = Query(..., description="Search query for company name"),
    limit: int = Query(10, ge=1, le=50, description="Maximum number of results"),
):
    """Search for companies in the benchmark data.

    Returns list of matching company names for auto-complete.
    """
    try:
        data = load_data()
        companies = data.get("companies", [])

        # Simple substring search (case-insensitive)
        query_lower = query.lower()
        matches = [
            {
                "company": c.get("company"),
                "city": c.get("city"),
                "categories": list(c.get("categories", {}).keys()),
            }
            for c in companies
            if query_lower in c.get("company", "").lower()
        ][:limit]

        return {
            "query": query,
            "count": len(matches),
            "companies": matches,
        }
    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="Salary benchmark data not configured"
        )