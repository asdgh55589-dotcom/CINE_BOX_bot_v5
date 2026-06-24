from typing import List, Optional
from config import config
from core.cache import search_cache, top10_cache
from core.logger import get_logger
from core.utils import fetch_json, translate_if_arabic

logger = get_logger(__name__)

_BASE = config.TMDB_BASE_URL
_KEY = config.TMDB_API_KEY

async def fetch_cinema_search(query: str, limit: int = 20) -> Optional[List[dict]]:
    if not _KEY:
        logger.error("TMDB_API_KEY not configured")
        return None

    translated_query = await translate_if_arabic(query)
    cache_key = f"cinema_search:{query.lower()}:{limit}"

    cached = await search_cache.get(cache_key)
    if cached is not None:
        return cached

    url = f"{_BASE}/search/multi"
    params = {
        "api_key": _KEY,
        "query": translated_query,
        "language": "ar-SA",
        "include_adult": "false"
    }

    data = await fetch_json(url, params=params)
    if not data:
        return None

    results = [r for r in data.get("results", []) if r.get("media_type") in ("movie", "tv")]
    await search_cache.set(cache_key, results)
    return results

async def fetch_cinema_by_id(tmdb_id: int, media_type: str) -> Optional[dict]:
    if not _KEY:
        return None

    cache_key = f"cinema_detail:{media_type}:{tmdb_id}"
    cached = await search_cache.get(cache_key)
    if cached is not None:
        return cached

    url = f"{_BASE}/{media_type}/{tmdb_id}"
    params = {
        "api_key": _KEY,
        "language": "ar-SA"
    }

    data = await fetch_json(url, params=params)
    if data:
        await search_cache.set(cache_key, data)
    return data

async def fetch_top_cinema(media_type: str = "movie", limit: int = 10) -> Optional[List[dict]]:
    if not _KEY:
        return None

    cache_key = f"cinema_top:{media_type}:{limit}"
    cached = await top10_cache.get(cache_key)
    if cached is not None:
        return cached

    url = f"{_BASE}/{media_type}/popular"
    params = {
        "api_key": _KEY,
        "language": "ar-SA",
        "page": 1
    }

    data = await fetch_json(url, params=params)
    if not data:
        return None

    results = data.get("results", [])[:limit]
    await top10_cache.set(cache_key, results)
    return results
