"""Simple in-memory LRU cache for performance optimization.

This provides a local-only cache that doesn't require Redis.
For multi-instance deployments, Redis can be enabled via environment variable.
"""
from __future__ import annotations

import time
from collections import OrderedDict
from functools import wraps
from threading import Lock
from typing import Any, Callable, TypeVar

T = TypeVar("T")

# Thread-safe LRU cache with TTL support
class LRUCache:
    def __init__(self, max_size: int = 100, ttl_seconds: int = 300):
        self.max_size = max_size
        self.ttl = ttl_seconds
        self._cache: OrderedDict[str, tuple[Any, float]] = OrderedDict()
        self._lock = Lock()

    def get(self, key: str) -> Any | None:
        with self._lock:
            if key in self._cache:
                value, timestamp = self._cache.pop(key)
                # Check TTL
                if time.time() - timestamp < self.ttl:
                    # Move to end (most recently used)
                    self._cache[key] = (value, timestamp)
                    return value
                # Expired, remove it
                del self._cache[key]
            return None

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            # Remove if exists (to update position)
            if key in self._cache:
                del self._cache[key]
            # Evict oldest if at capacity
            while len(self._cache) >= self.max_size:
                self._cache.popitem(last=False)
            self._cache[key] = (value, time.time())

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()

    def __contains__(self, key: str) -> bool:
        return self.get(key) is not None


# Global cache instances for different use cases
job_match_cache = LRUCache(max_size=500, ttl_seconds=300)  # 5 min TTL
jd_analysis_cache = LRUCache(max_size=200, ttl_seconds=600)  # 10 min TTL
user_profile_cache = LRUCache(max_size=1000, ttl_seconds=120)  # 2 min TTL


def cached(cache: LRUCache):
    """Decorator to cache function results."""
    def decorator(func: Callable[T]) -> Callable[T]:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Create cache key from function args
            key_parts = [func.__name__] + [str(a) for a in args]
            if kwargs:
                key_parts.append(str(sorted(kwargs.items())))
            key = ":".join(key_parts)

            result = cache.get(key)
            if result is None:
                result = func(*args, **kwargs)
                cache.set(key, result)
            return result
        return wrapper
    return decorator


def cache_key(func: Callable, *args, **kwargs) -> str:
    """Generate a cache key from function arguments."""
    key_parts = [func.__name__] + [str(a) for a in args]
    if kwargs:
        key_parts.append(str(sorted(kwargs.items())))
    return ":".join(key_parts)