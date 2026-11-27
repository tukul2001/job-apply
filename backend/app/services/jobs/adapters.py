"""Built-in job source adapters.

The JSON feed adapter is deterministic and network-free: it accepts a local
path or URL containing a JSON document (list of jobs, or {"jobs": [...]}),
normalizes each entry into a JobRecord, and invents a stable external id
when one is missing.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from app.services.jobs.source import JobRecord, JobSourceAdapter, stable_external_id


class JsonFeedAdapter(JobSourceAdapter):
    name = "json_feed"

    def fetch(self, url_or_query: str = "", **kwargs: Any) -> list[JobRecord]:
        text = self._load(url_or_query)
        data = json.loads(text)
        items = data.get("jobs") if isinstance(data, dict) else data
        if not isinstance(items, list):
            raise ValueError("JSON feed must be a list of jobs or {'jobs': [...]}")
        return [self._to_record(item) for item in items]

    @staticmethod
    def _load(url_or_query: str) -> str:
        path = Path(url_or_query)
        if path.exists():
            return path.read_text()
        # Fetch over HTTP(S) — works for any local or public URL.
        resp = httpx.get(url_or_query, timeout=30)
        resp.raise_for_status()
        return resp.text

    @staticmethod
    def _to_record(item: dict[str, Any]) -> JobRecord:
        ext_id = str(item.get("external_id") or item.get("id") or "")
        title = str(item.get("title") or "")
        company = str(item.get("company") or item.get("employer") or "")
        if not title and not company:
            raise ValueError(f"Job entry missing title: {item!r}")
        return JobRecord(
            external_id=ext_id or stable_external_id(title, company, str(item.get("url") or "")),
            title=title,
            company=company,
            location=str(item.get("location") or item.get("workplace") or ""),
            remote=bool(item.get("remote", False)),
            description=str(item.get("description") or item.get("jd") or ""),
            url=str(item.get("url") or item.get("apply_url") or ""),
            salary_range=str(item.get("salary") or item.get("salary_range") or ""),
            source="json_feed",
            raw=item,
        )


# A manual import adapter: the UI/API body is already a JobRecord-shaped dict.
class ManualAdapter(JobSourceAdapter):
    name = "manual"

    def fetch(self, url_or_query: str = "", **kwargs: Any) -> list[JobRecord]:
        item = kwargs.get("job") or {}
        if not item:
            return []
        record = JsonFeedAdapter._to_record(item)
        record.source = "manual"
        record.external_id = record.external_id or stable_external_id(
            record.title, record.company, record.url
        )
        return [record]


def build_default_registry() -> "SourceRegistry":
    from app.services.jobs.source import SourceRegistry

    registry = SourceRegistry()
    registry.register(JsonFeedAdapter())
    registry.register(ManualAdapter())
    return registry
