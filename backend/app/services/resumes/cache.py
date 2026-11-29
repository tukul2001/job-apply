"""Resume parsing caching utilities."""
from __future__ import annotations

import hashlib
from typing import Optional
from functools import lru_cache

from datetime import datetime, timezone


def content_hash(data: bytes) -> str:
    """Generate a hash of resume content for caching."""
    return hashlib.sha256(data).hexdigest()


# LRU cache for parsed resume results
# Max 500 resumes cached, each cache entry keeps the parsed result for 10 minutes
_resume_parser_cache: dict[str, tuple['ParsedResume', float]] = {}
_max_cached_resumes = 500


def invalidate_resume_cache(user_id: int) -> None:
    """Invalidate resume cache entries for a user."""
    # The in-memory cache doesn't track user ownership, so we rely on TTL
    # In production, you'd track user_id -> cache keys mapping
    pass


def is_cache_valid(entry: tuple, ttl: float = 600.0) -> bool:
    """Check if a cache entry is still valid."""
    _, timestamp = entry
    return (datetime.now(timezone.utc).timestamp() - timestamp) < ttl