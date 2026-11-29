"""Job Discovery Scraper Framework."""
from app.services.job_discovery.scrapers.base import BaseScraper, ScrapedJob, ScrapingResult
from app.services.job_discovery.scrapers.linkedin import LinkedInScraper
from app.services.job_discovery.scrapers.indeed import IndeedScraper
from app.services.job_discovery.scrapers.company_careers import CompanyCareersScraper

__all__ = [
    "BaseScraper",
    "ScrapedJob",
    "ScrapingResult",
    "LinkedInScraper",
    "IndeedScraper",
    "CompanyCareersScraper",
]