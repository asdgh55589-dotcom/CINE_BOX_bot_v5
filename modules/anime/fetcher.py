"""
CINE BOX – Anime Fetcher  (Jikan v4)
================================================================================
مسؤول عن جلب بيانات الأنمي من Jikan API v4.

الدوال الرئيسية:
  fetch_anime_search(query, limit)  → بحث بالاسم (+ تحليل name+year)
  fetch_anime_by_id(mal_id)         → تفاصيل عمل بالمعرّف
  fetch_top_anime(limit)            → قائمة أفضل 10 أنميات

التحسينات في v5.0:
  [✓] parse_name_year_query() — استخراج السنة من الاستعلام ودمجها في الفلترة
  [✓] filter_by_year() — تصفية النتائج محلياً إذا طلب المستخدم سنة محددة
  [✓] smart_filter_results() مع الترتيب الثلاثي (exact > partial > popular)
  [✓] order_by=score + sort=desc لضمان جودة النتائج المُجلَبة
  [✓] Short query guard (≤ 3 chars) يُقلل fetch_limit
  [✓] Cache: search_cache TTL=1h, top10_cache TTL=2h
  [✓] Jikan rate-limit delay 0.5s بين الطلبات
  [✓] try/except/finally حول كل استدعاء شبكي
  [✓] .get() في كل وصول للـ dict — لا KeyError

Jikan v4 Rate Limits:
  • 3 requests/second
  • 60 requests/minute
================================================================================
"""

import asyncio
from typing import List, Optional

from config import config
from core.cache import search_cache, top10_cache
from core.logger import get_logger
from core.utils import fetch_json, filter_by_year, parse_name_year_query, smart_filter_results, translate_if_arabic

logger = get_logger(__name__)

# رابط Jikan API v4
_BASE = config.JIKAN_BASE_URL


async def fetch_anime_search(query: str, limit: int = 25) -> Optional[List[dict]]:
    """
    بحث عن أنمي بالاسم عبر Jikan API v4.

    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    [✓] ميزة name+year search:
        - إذا أدخل المستخدم "Naruto 2010"، تُستخرج السنة آليًا.
        - يُرسَل "Naruto" فقط إلى API (أفضل نتائج من Jikan).
        - بعد الجلب، تُفلتَر النتائج محلياً حسب سنة 2010.
        - إذا لم يُوجد تطابق للسنة → تُعاد كل النتائج (Fallback آمن).

    [✓] Smart filtering بعد الجلب:
        - يُعاد ترتيب النتائج حسب مدى تطابقها مع استعلام المستخدم.
        - الترتيب: Exact Match → Partial Match → Popularity.

    [✓] Short query guard:
        - استعلامات ≤ 3 أحرف تُقلل fetch_limit إلى 10.
        - تمنع إرجاع نتائج عشوائية غير ذات صلة.

    [✓] Cache: مفتاح مركّب من (query + limit) — TTL = 1 ساعة.

    Args:
        query: نص البحث من المستخدم (قد يحتوي على سنة).
        limit: العدد الأقصى للنتائج (25 كحد أقصى لـ Jikan).

    Returns:
        قائمة مُفلترة ومرتّبة من raw dicts، أو None عند الفشل.
    """
    clean_query = query.strip()
    if not clean_query:
        return []

    # ── [✓] ترجمة الاستعلام إذا كان بالعربية ───────────────────────────────
    translated_query = await translate_if_arabic(clean_query)

    # ── [✓] استخراج السنة من الاستعلام (ميزة name+year) ─────────────────────
    # parse_name_year_query يُعيد ("Naruto", 2010) أو ("Naruto", None)
    search_name, year_filter = parse_name_year_query(translated_query)

    # cache_key يشمل الاستعلام الكامل (مع السنة إن وُجدت) لضمان الفرادة
    cache_key = f"anime_search:{clean_query.lower()}:{limit}"

    # ── Cache hit ─────────────────────────────────────────────────────────────
    try:
        cached = await search_cache.get(cache_key)
        if cached is not None:
            logger.debug("anime_search: cache hit for query='%s'", clean_query)
            return cached
    except Exception as exc:
        # فشل قراءة Cache ليس مميتاً — نكمل بطلب شبكي
        logger.warning("Cache read error (anime_search): %s", exc)

    # ── [✓] Short query guard ─────────────────────────────────────────────────
    # الاستعلامات القصيرة جداً (مثل "op") تعطي نتائج عشوائية كثيرة
    # نُقلل fetch_limit لتحسين الدقة
    is_short = len(search_name) <= 3
    fetch_limit = min(10, limit) if is_short else min(limit, 25)

    # ── Jikan rate-limit delay ─────────────────────────────────────────────────
    # نحترم معدل Jikan (3 طلبات/ثانية) بالانتظار قبل كل طلب
    await asyncio.sleep(config.JIKAN_RATE_LIMIT_DELAY)

    # ── إعداد طلب البحث ───────────────────────────────────────────────────────
    url = f"{_BASE}/anime"
    params = {
        "q":        search_name,    # الاسم مجرداً من السنة
        "limit":    fetch_limit,
        "order_by": "score",        # [✓] أعلى تقييم أولاً من API
        "sort":     "desc",         # [✓] ترتيب تنازلي
        "sfw":      "false",        # [✓] نُدير تحذيرات المحتوى بأنفسنا
    }

    data = None
    try:
        data = await fetch_json(url, params=params)
    except Exception as exc:
        logger.error(
            "fetch_anime_search: exception for query='%s': %s", clean_query, exc,
            exc_info=True,
        )
        return None
    finally:
        # finally block: يُنفَّذ دائماً — للتنظيف المستقبلي إن لزم
        pass

    if data is None:
        logger.error("fetch_anime_search: fetch_json returned None for query='%s'", clean_query)
        return None

    # ── [✓] Data Validation: .get() يمنع KeyError ────────────────────────────
    raw_results: List[dict] = data.get("data", []) or []

    if not raw_results:
        logger.info("fetch_anime_search: empty API response for query='%s'", clean_query)
        return []

    # ── [✓] فلترة السنة (إذا أدخل المستخدم اسم + سنة) ───────────────────────
    # مثال: "naruto 2010" → نُفلتر النتائج التي تطابق 2010
    if year_filter is not None:
        raw_results = filter_by_year(raw_results, year_filter)
        logger.debug(
            "fetch_anime_search: year filter=%d applied, results=%d",
            year_filter, len(raw_results),
        )

    # ── [✓] Smart Filtering + 3-Tier Sorting ──────────────────────────────────
    # الترتيب: Exact Match (sim=1.0) → Partial Match (0.4-1.0) → Popularity
    filtered = smart_filter_results(
        raw_list=raw_results,
        query=search_name,              # نُطابق بالاسم المجرد (بدون السنة)
        title_key="title",
        english_key="title_english",
        synonyms_key="synonyms",
        threshold=0.4,
    )

    # ── تخزين في Cache ────────────────────────────────────────────────────────
    try:
        await search_cache.set(cache_key, filtered)
    except Exception as exc:
        logger.warning("Cache write error (anime_search): %s", exc)

    logger.info(
        "fetch_anime_search: %d/%d results after filter for query='%s' (year=%s)",
        len(filtered), len(data.get("data", [])), clean_query, year_filter,
    )
    return filtered


async def fetch_anime_by_id(mal_id: int) -> Optional[dict]:
    """
    جلب التفاصيل الكاملة لأنمي محدد بالـ MAL ID.

    يُستدعى عند ضغط المستخدم على زر نتيجة بحث (detail_anime:<id>).

    [✓] Cache: TTL = 1 ساعة (search_cache)
    [✓] Robust Error Handling: try/except/finally
    [✓] Data Validation: .get() على كل الحقول

    Args:
        mal_id: المعرّف الرقمي للأنمي في MyAnimeList.

    Returns:
        Raw anime dict كامل، أو None عند الفشل.
    """
    cache_key = f"anime_detail:{mal_id}"

    # ── Cache hit ─────────────────────────────────────────────────────────────
    try:
        cached = await search_cache.get(cache_key)
        if cached is not None:
            logger.debug("anime_detail: cache hit for mal_id=%d", mal_id)
            return cached
    except Exception as exc:
        logger.warning("Cache read error (anime_detail): %s", exc)

    await asyncio.sleep(config.JIKAN_RATE_LIMIT_DELAY)

    url = f"{_BASE}/anime/{mal_id}"
    data = None
    try:
        data = await fetch_json(url)
    except Exception as exc:
        logger.error("fetch_anime_by_id: exception for mal_id=%d: %s", mal_id, exc, exc_info=True)
        return None
    finally:
        pass

    if data is None:
        logger.error("fetch_anime_by_id: fetch_json returned None for mal_id=%d", mal_id)
        return None

    # Jikan v4 يُغلّف النتيجة في {"data": {...}}
    result: dict = data.get("data") or {}

    if not result:
        logger.warning("fetch_anime_by_id: empty data for mal_id=%d", mal_id)
        return None

    # ── تخزين في Cache ────────────────────────────────────────────────────────
    try:
        await search_cache.set(cache_key, result)
    except Exception as exc:
        logger.warning("Cache write error (anime_detail): %s", exc)

    return result


async def fetch_top_anime(limit: int = 10) -> Optional[List[dict]]:
    """
    جلب قائمة أفضل الأنميات تقييماً من Jikan.

    يُستدعى عند الضغط على زر "أفضل 10 أنميات" في القائمة الرئيسية.

    [✓] Cache: TTL = 2 ساعة (top10_cache) — القوائم أبطأ في التغير
    [✓] Robust Error Handling: try/except/finally
    [✓] Data Validation: .get() على كل الحقول

    Args:
        limit: عدد النتائج المطلوبة (الافتراضي 10، الحد الأقصى 25).

    Returns:
        قائمة raw dicts مرتّبة حسب الترتيب، أو None عند الفشل.
    """
    cache_key = f"anime_top:{limit}"

    # ── Cache hit ─────────────────────────────────────────────────────────────
    try:
        cached = await top10_cache.get(cache_key)
        if cached is not None:
            logger.debug("anime_top: cache hit")
            return cached
    except Exception as exc:
        logger.warning("Cache read error (anime_top): %s", exc)

    await asyncio.sleep(config.JIKAN_RATE_LIMIT_DELAY)

    url = f"{_BASE}/top/anime"
    # limit: Jikan يقبل حتى 25 — نُقيّد على ذلك
    params = {"limit": min(limit, 25)}

    data = None
    try:
        data = await fetch_json(url, params=params)
    except Exception as exc:
        logger.error("fetch_top_anime: exception: %s", exc, exc_info=True)
        return None
    finally:
        pass

    if data is None:
        logger.error("fetch_top_anime: fetch_json returned None")
        return None

    results: List[dict] = (data.get("data") or [])[:limit]

    # ── تخزين في Cache ────────────────────────────────────────────────────────
    try:
        await top10_cache.set(cache_key, results)
    except Exception as exc:
        logger.warning("Cache write error (anime_top): %s", exc)

    logger.info("fetch_top_anime: fetched %d entries", len(results))
    return results
