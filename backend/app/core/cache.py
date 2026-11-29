"""Performance caching layer for the AI Career Agent backend.

Provides in-memory LRU cache for expensive operations with optional
Redis backend for distributed deployments.

Usage:
    from app.core.cache import cache, get_cache_manager

    # Decorator for simple caching
    @cache(ttl=300)  # 5 minutes TTL
    def expensive_operation(x):
        ...

    # Cache manager for explicit control
    cache_mgr = get_cache_manager()
    cache_mgr.set("key", value, ttl=60)
    value = cache_mgr.get("key")
"""
from __future__ import annotations

import time
from collections import OrderedDict
from functools import wraps
from typing import Any, Callable, Hashable, Optional, TypeVar, cast
import threading
import hashlib
import json

F = TypeVar('F')


class LRUCache:
    """Thread-safe LRU cache with TTL support.

    This is a simple in-memory cache that evicts least-recently-used entries
    when capacity is exceeded. Entries also expire after their TTL.
    """

    def __init__(self, maxsize: int = 1000, default_ttl: float = 300.0):
        self.maxsize = maxsize
        self.default_ttl = default_ttl
        self._cache: OrderedDict[str, tuple[Any, float, float]] = OrderedDict()  # key -> (value, ttl, created_at)
        self._lock = threading.RLock()
        self._hits = 0
        self._misses = 0

    def _evict_expired(self) -> None:
        """Remove expired entries to keep cache clean."""
        now = time.time()
        expired_keys = [
            k for k, (_, ttl, created_at) in list(self._cache.items())
            if now - created_at > ttl
        ]
        for k in expired_keys:
            del self._cache[k]

    def get(self, key: str) -> Any:
        """Get a value from the cache. Returns None if not found or expired."""
        with self._lock:
            if key in self._cache:
                value, ttl, created_at = self._cache[key]
                if time.time() - created_at <= ttl:
                    # Move to end (most recently used)
                    self._cache.move_to_end(key)
                    self._hits += 1
                    return value
                else:
                    # Expired
                    del self._cache[key]
            self._misses += 1
            return None

    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> None:
        """Set a value in the cache."""
        with self._lock:
            self._evict_expired()
            if key in self._cache:
                # Update existing
                self._cache.move_to_end(key)
                self._cache[key] = (value, ttl or self.default_ttl, time.time())
            else:
                # Add new, evict if needed
                if len(self._cache) >= self.maxsize:
                    self._cache.popitem(last=False)  # Remove least recently used
                self._cache[key] = (value, ttl or self.default_ttl, time.time())

    def delete(self, key: str) -> bool:
        """Remove a key from the cache."""
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False

    def clear(self) -> None:
        """Clear all entries from the cache."""
        with self._lock:
            self._cache.clear()

    def get_stats(self) -> dict:
        """Get cache statistics."""
        with self._lock:
            total = self._hits + self._misses
            return {
                'hits': self._hits,
                'misses': self._misses,
                'hit_rate': self._hits / total if total > 0 else 0.0,
                'size': len(self._cache),
                'maxsize': self.maxsize,
            }


class CacheManager:
    """Global cache manager with multiple named caches."""

    def __init__(self, default_maxsize: int = 1000, default_ttl: float = 300.0):
        self._caches: dict[str, LRUCache] = {}
        self._default_maxsize = default_maxsize
        self._default_ttl = default_ttl
        self._lock = threading.Lock()

    def get_cache(self, name: str = 'default') -> LRUCache:
        """Get or create a named cache."""
        with self._lock:
            if name not in self._caches:
                self._caches[name] = LRUCache(self._default_maxsize, self._default_ttl)
            return self._caches[name]

    def set(self, name: str, key: str, value: Any, ttl: Optional[float] = None) -> None:
        """Set a value in a named cache."""
        self.get_cache(name).set(key, value, ttl)

    def get(self, name: str, key: str) -> Any:
        """Get a value from a named cache."""
        return self.get_cache(name).get(key)

    def delete_pattern(self, pattern: str) -> int:
        """Delete all keys matching a pattern (simple prefix match)."""
        count = 0
        for cache in self._caches.values():
            if pattern in cache._cache:
                del cache._cache[pattern]
                count += 1
        return count

    def clear_all(self) -> None:
        """Clear all caches."""
        for cache in self._caches.values():
            cache.clear()

    def get_stats(self) -> dict:
        """Get stats for all caches."""
        return {name: cache.get_stats() for name, cache in self._caches.items()}


# Global default cache manager
_default_manager: Optional[CacheManager] = None
_manager_lock = threading.Lock()


def get_cache_manager() -> CacheManager:
    """Get the global cache manager."""
    global _default_manager
    if _default_manager is None:
        with _manager_lock:
            if _default_manager is None:
                _default_manager = CacheManager()
    return _default_manager


# Decorator for easy caching
def cache(
    ttl: float = 300.0,
    key_func: Optional[Callable[..., str]] = None,
    cache_name: str = 'default',
) -> Callable[[F], F]:
    """Decorator to cache function results.

    Args:
        ttl: Time-to-live in seconds
        key_func: Optional function to generate cache key from args
        cache_name: Name of the cache to use

    Example:
        @cache(ttl=300)
        def expensive_computation(x, y):
            return x * y + some_slow_operation()

        # Custom key function
        @cache(ttl=60, key_func=lambda user_id, job_id: f"match:{user_id}:{job_id}")
        def compute_match(user_id, job_id):
            ...
    """
    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args, **kwargs):
            manager = get_cache_manager()
            cache_obj = manager.get_cache(cache_name)

            # Generate cache key
            if key_func:
                key = key_func(*args, **kwargs)
            else:
                # Default key: function name + args repr
                key_parts = [func.__name__, repr(args), repr(sorted(kwargs.items()))]
                key = hashlib.sha256(json.dumps(key_parts, default=str).encode()).hexdigest()

            # Try to get from cache
            cached_result = cache_obj.get(key)
            if cached_result is not None:
                return cached_result

            # Compute and cache
            result = func(*args, **kwargs)
            cache_obj.set(key, result, ttl=ttl)
            return result

        # Add cache control attributes
        def invalidate(*args, **kwargs):
            """Invalidate this specific call's cache entry."""
            manager = get_cache_manager()
            cache_obj = manager.get_cache(cache_name)
            if key_func:
                key = key_func(*args, **kwargs)
            else:
                key_parts = [func.__name__, repr(args), repr(sorted(kwargs.items()))]
                key = hashlib.sha256(json.dumps(key_parts, default=str).encode()).hexdigest()
            cache_obj.delete(key)

        wrapper.invalidate = invalidate  # type: ignore
        wrapper.cache_clear = lambda: manager.get_cache(cache_name).clear()  # type: ignore
        wrapper.cache_stats = lambda: manager.get_cache(cache_name).get_stats()  # type: ignore

        return cast(F, wrapper)
    return decorator


def cache_key(pattern: str, *args: Any, **kwargs: Any) -> str:
    """Generate a consistent cache key from a pattern and arguments."""
    parts = [pattern]
    parts.extend(repr(a) for a in args)
    parts.extend(f"{k}={repr(v)}" for k, v in sorted(kwargs.items()))
    return hashlib.sha256(json.dumps(parts, default=str).encode()).hexdigest()


# Convenience function for match score caching
def match_score_key(user_id: int, job_id: int, resume_id: int | None = None) -> str:
    """Generate a cache key for job matching results."""
    if resume_id:
        return f"match:{user_id}:{job_id}:{resume_id}"
    return f"match:{user_id}:{job_id}"


# Convenience function for JD analysis caching
def jd_analysis_key(user_id: int, job_id: int) -> str:
    """Generate a cache key for JD analysis."""
    return f"jd:{user_id}:{job_id}"


# Convenience function for skill extraction caching
def skill_extraction_key(content_hash: str) -> str:
    """Generate a cache key for skill extraction from resume content."""
    return f"skills:{content_hash}"