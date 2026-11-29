"""Job Discovery Service Package."""
from app.services.job_discovery.scrapers import (
    BaseScraper,
    ScrapedJob,
    ScrapingResult,
    LinkedInScraper,
    IndeedScraper,
    CompanyCareersScraper,
)

__all__ = [
    "BaseScraper",
    "ScrapedJob",
    "ScrapingResult",
    "LinkedInScraper",
    "IndeedScraper",
    "CompanyCareersScraper",
]