"""Job source adapters.

A source adapter normalizes job data from one channel (JSON feed, job board,
manual import) into provider-neutral `JobRecord`s. The ingestion service is
decoupled from adapters through the registry, so new sources can be added
without touching ingestion logic.
"""
from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class JobRecord:
    external_id: str
    title: str
    company: str = ""
    location: str = ""
    remote: bool = False
    description: str = ""
    url: str = ""
    salary_range: str = ""
    source: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


class JobSourceAdapter(ABC):
    """Interface every job source implements."""

    name: str = "base"

    @abstractmethod
    def fetch(self, url_or_query: str = "", **kwargs: Any) -> list[JobRecord]:
        """Return normalized job records. Empty list = nothing found."""


class SourceRegistry:
    def __init__(self) -> None:
        self._sources: dict[str, JobSourceAdapter] = {}

    def register(self, adapter: JobSourceAdapter) -> None:
        self._sources[adapter.name] = adapter

    def get(self, name: str) -> JobSourceAdapter | None:
        return self._sources.get(name)

    @property
    def names(self) -> list[str]:
        return list(self._sources)


def stable_external_id(title: str, company: str, url: str = "") -> str:
    """Deterministic id for records that ship none."""
    digest = hashlib.sha1(f"{title}|{company}|{url}".encode()).hexdigest()[:16]
    return f"hash_{digest}"
