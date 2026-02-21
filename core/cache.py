"""
CINE BOX – Cache Module
Provides an asynchronous, thread-safe, TTL-based in-memory cache with LRU eviction.
No external dependencies required.
"""

import asyncio
import time
from collections import OrderedDict
from typing import Any, Optional, Tuple

from config import config
from core.logger import get_logger

logger = get_logger(__name__)


class TTLCache:
    """
    Async-safe LRU cache with per-entry time-to-live (TTL) expiry.

    Entries are stored as (value, expiry_timestamp) pairs inside an
    OrderedDict so that LRU eviction removes the least-recently-used
    entry when the cache exceeds ``max_size``.

    All mutating operations are protected by an asyncio.Lock so the
    cache can safely be used inside coroutines running on the same
    event loop.
    """

    def __init__(
        self,
        default_ttl: int = config.CACHE_TTL_SECONDS,
        max_size: int = config.CACHE_MAX_SIZE,
    ) -> None:
        self._store: OrderedDict[str, Tuple[Any, float]] = OrderedDict()
        self._default_ttl = default_ttl
        self._max_size = max_size
        self._lock = asyncio.Lock()
        self._hits = 0
        self._misses = 0

    # ─── Public API ───────────────────────────────────────────────────────────

    async def get(self, key: str) -> Optional[Any]:
        """
        Retrieve a value by key.

        Returns ``None`` if the key does not exist or has expired.
        Moves a valid entry to the end (most-recently-used position).
        """
        async with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self._misses += 1
                return None

            value, expiry = entry
            if time.monotonic() > expiry:
                # Expired — remove and return cache-miss
                del self._store[key]
                self._misses += 1
                logger.debug("Cache MISS (expired): %s", key)
                return None

            # Move to end to mark as recently used
            self._store.move_to_end(key)
            self._hits += 1
            logger.debug("Cache HIT: %s", key)
            return value

    async def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
    ) -> None:
        """
        Store a value with an optional TTL override.

        If the cache is at capacity, the least-recently-used entry is
        evicted before inserting the new one.
        """
        effective_ttl = ttl if ttl is not None else self._default_ttl
        expiry = time.monotonic() + effective_ttl

        async with self._lock:
            if key in self._store:
                # Update in-place and promote to MRU position
                self._store.move_to_end(key)
            elif len(self._store) >= self._max_size:
                # Evict least-recently-used entry
                evicted_key, _ = self._store.popitem(last=False)
                logger.debug("Cache evicted (LRU): %s", evicted_key)

            self._store[key] = (value, expiry)
            logger.debug("Cache SET: %s (TTL=%ds)", key, effective_ttl)

    async def delete(self, key: str) -> bool:
        """Remove a key explicitly. Returns True if the key existed."""
        async with self._lock:
            if key in self._store:
                del self._store[key]
                logger.debug("Cache DELETE: %s", key)
                return True
            return False

    async def clear(self) -> None:
        """Wipe all entries from the cache."""
        async with self._lock:
            count = len(self._store)
            self._store.clear()
            logger.info("Cache cleared (%d entries removed)", count)

    async def purge_expired(self) -> int:
        """
        Remove all expired entries.

        Returns the number of entries removed.
        Useful for periodic background maintenance.
        """
        now = time.monotonic()
        expired_keys = []

        async with self._lock:
            for key, (_, expiry) in list(self._store.items()):
                if now > expiry:
                    expired_keys.append(key)
            for key in expired_keys:
                del self._store[key]

        if expired_keys:
            logger.debug("Cache purged %d expired entries", len(expired_keys))

        return len(expired_keys)

    # ─── Stats & helpers ──────────────────────────────────────────────────────

    @property
    def size(self) -> int:
        """Current number of entries (including potentially expired ones)."""
        return len(self._store)

    @property
    def stats(self) -> dict:
        """Return hit/miss statistics."""
        total = self._hits + self._misses
        hit_rate = (self._hits / total * 100) if total else 0.0
        return {
            "hits": self._hits,
            "misses": self._misses,
            "total_requests": total,
            "hit_rate_pct": round(hit_rate, 2),
            "current_size": self.size,
            "max_size": self._max_size,
        }


# ─── Singleton caches ─────────────────────────────────────────────────────────

# General-purpose search-result cache
search_cache = TTLCache(
    default_ttl=config.CACHE_TTL_SECONDS,
    max_size=config.CACHE_MAX_SIZE,
)

# Longer-lived cache for Top-10 lists (changes less frequently)
top10_cache = TTLCache(
    default_ttl=config.CACHE_TTL_TOP10_SECONDS,
    max_size=50,
)
