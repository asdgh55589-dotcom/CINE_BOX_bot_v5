"""
CINE BOX – Manga Fetcher  (Jikan v4)
================================================================================
مسؤول عن جلب بيانات المانجا من Jikan API v4.

الدوال الرئيسية:
  fetch_manga_search(query, limit) → بحث بالاسم (+ تحليل name+year)
  fetch_manga_by_id(mal_id)        → تفاصيل مانجا بالمعرّف
  fetch_top_manga(limit)           → قائمة أفضل 10 مانجا

التحسينات في v5.0:
  [✓] parse_name_year_query() + filter_by_year() — دعم "One Piece 2000"
  [✓] order_by=score + sort=desc — الأعمال الأعلى تقييماً أولاً
  [✓] Short query guard — حماية من الاستعلامات القصيرة
  [✓] smart_filter_results() بالترتيب الثلاثي
  [✓] Cache: search_cache TTL=1h, top10_cache TTL=2h
  [✓] try/except/finally حول كل استدعاء شبكي
  [✓] .get() في كل وصول للـ dict
================================================================================
"""

import asyncio
from typing import List, Optional

from config import config
from core.cache import search_cache, top10_cache
from core.logger import get_logger
from core.utils import fetch_json, filter_by_year, parse_name_year_query, smart_filter_results, translate_if_arabic

logger = get_logger(__name__)

_BASE = config.JIKAN_BASE_URL


async def fetch_manga_search(query: str, limit: int = 25) -> Optional[List[dict]]:
    """
    بحث عن مانجا بالاسم عبر Jikan API v4.

    [✓] name+year search: "One Piece 2000" → search="One Piece" + filter(year=2000)
    [✓] order_by=score + sort=desc — أفضل النتائج تقييماً تظهر أولاً
    [✓] Short query guard: ≤ 3 أحرف → fetch_limit = 10
    [✓] smart_filter_results() → ترتيب دقيق بعد الجلب
    [✓] Cache: TTL = 1 ساعة
    [✓] try/except/finally + .get() — لا crash محتمل

    Args:
        query: نص البحث من المستخدم.
        limit: العدد الأقصى للنتائج (الحد الأقصى لـ Jikan = 25).

    Returns:
        قائمة مُفلترة من raw dicts، أو None عند الفشل.
    """
    clean_query = query.strip()
    if not clean_query:
        return []

    # ── [✓] ترجمة الاستعلام إذا كان بالعربية ───────────────────────────────
    translated_query = await translate_if_arabic(clean_query)

    # ── [✓] name+year extraction ──────────────────────────────────────────────
    search_name, year_filter = parse_name_year_query(translated_query)

    cache_key = f"manga_search:{clean_query.lower()}:{limit}"

    # ── Cache hit ─────────────────────────────────────────────────────────────
    try:
        cached = await search_cache.get(cache_key)
        if cached is not None:
            logger.debug("manga_search: cache hit for query='%s'", clean_query)
            return cached
    except Exception as exc:
        logger.warning("Cache read error (manga_search): %s", exc)

    # ── [✓] Short query guard ─────────────────────────────────────────────────
    is_short = len(search_name) <= 3
    fetch_limit = min(10, limit) if is_short else min(limit, 25)

    await asyncio.sleep(config.JIKAN_RATE_LIMIT_DELAY)

    url = f"{_BASE}/manga"
    params = {
        "q":        search_name,   # الاسم بدون السنة
        "limit":    fetch_limit,
        "order_by": "score",       # [✓] أعلى تقييم أولاً
        "sort":     "desc",        # [✓] تنازلي
        "sfw":      "false",       # [✓] نُدير التحذيرات بأنفسنا
    }

    data = None
    try:
        data = await fetch_json(url, params=params)
    except Exception as exc:
        logger.error(
            "fetch_manga_search: exception for query='%s': %s", clean_query, exc,
            exc_info=True,
        )
        return None
    finally:
        pass

    if data is None:
        logger.error("fetch_manga_search: fetch_json returned None for query='%s'", clean_query)
        return None

    raw_results: List[dict] = data.get("data", []) or []

    if not raw_results:
        return []

    # ── [✓] Year filter ───────────────────────────────────────────────────────
    if year_filter is not None:
        raw_results = filter_by_year(raw_results, year_filter)
        logger.debug(
            "fetch_manga_search: year filter=%d applied, results=%d",
            year_filter, len(raw_results),
        )

    # ── [✓] Smart Filtering + 3-Tier Sort ────────────────────────────────────
    filtered = smart_filter_results(
        raw_list=raw_results,
        query=search_name,
        title_key="title",
        english_key="title_english",
        synonyms_key="synonyms",
        threshold=0.4,
    )

    try:
        await search_cache.set(cache_key, filtered)
    except Exception as exc:
        logger.warning("Cache write error (manga_search): %s", exc)

    logger.info(
        "fetch_manga_search: %d/%d results after filter for query='%s' (year=%s)",
        len(filtered), len(data.get("data", [])), clean_query, year_filter,
    )
    return filtered


async def fetch_manga_by_id(mal_id: int) -> Optional[dict]:
    """
    جلب التفاصيل الكاملة لمانجا محددة بالـ MAL ID.

    [✓] Cache TTL = 1 ساعة (search_cache)
    [✓] try/except/finally + .get()

    Args:
        mal_id: المعرّف الرقمي للمانجا في MyAnimeList.

    Returns:
        Raw manga dict، أو None عند الفشل.
    """
    cache_key = f"manga_detail:{mal_id}"

    try:
        cached = await search_cache.get(cache_key)
        if cached is not None:
            return cached
    except Exception as exc:
        logger.warning("Cache read error (manga_detail): %s", exc)

    await asyncio.sleep(config.JIKAN_RATE_LIMIT_DELAY)

    url = f"{_BASE}/manga/{mal_id}"
    data = None
    try:
        data = await fetch_json(url)
    except Exception as exc:
        logger.error("fetch_manga_by_id: exception for mal_id=%d: %s", mal_id, exc, exc_info=True)
        return None
    finally:
        pass

    if data is None:
        logger.error("fetch_manga_by_id: fetch_json returned None for mal_id=%d", mal_id)
        return None

    result: dict = data.get("data") or {}
    if not result:
        logger.warning("fetch_manga_by_id: empty data for mal_id=%d", mal_id)
        return None

    try:
        await search_cache.set(cache_key, result)
    except Exception as exc:
        logger.warning("Cache write error (manga_detail): %s", exc)

    return result


async def fetch_top_manga(limit: int = 10) -> Optional[List[dict]]:
    """
    جلب قائمة أفضل المانجا تقييماً من Jikan.

    [✓] Cache TTL = 2 ساعة (top10_cache)
    [✓] try/except/finally + .get()

    Args:
        limit: عدد النتائج المطلوبة.

    Returns:
        قائمة raw dicts، أو None عند الفشل.
    """
    cache_key = f"manga_top:{limit}"

    try:
        cached = await top10_cache.get(cache_key)
        if cached is not None:
            logger.debug("manga_top: cache hit")
            return cached
    except Exception as exc:
        logger.warning("Cache read error (manga_top): %s", exc)

    await asyncio.sleep(config.JIKAN_RATE_LIMIT_DELAY)

    url = f"{_BASE}/top/manga"
    params = {"limit": min(limit, 25)}

    data = None
    try:
        data = await fetch_json(url, params=params)
    except Exception as exc:
        logger.error("fetch_top_manga: exception: %s", exc, exc_info=True)
        return None
    finally:
        pass

    if data is None:
        logger.error("fetch_top_manga: fetch_json returned None")
        return None

    results: List[dict] = (data.get("data") or [])[:limit]

    try:
        await top10_cache.set(cache_key, results)
    except Exception as exc:
        logger.warning("Cache write error (manga_top): %s", exc)

    logger.info("fetch_top_manga: fetched %d entries", len(results))
    return results
