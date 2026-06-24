"""
CINE BOX – Manhua Fetcher  (AniList GraphQL, countryOfOrigin=CN)
================================================================================
مسؤول عن جلب بيانات المانها الصينية من AniList عبر GraphQL.

الدوال الرئيسية:
  fetch_manhua_search(query, limit) → بحث بالاسم (+ تحليل name+year)
  fetch_manhua_by_id(anilist_id)    → تفاصيل مانها بمعرّف AniList
  fetch_top_manhua(limit)           → قائمة أفضل 10 مانها

التحسينات في v5.0:
  [✓] parse_name_year_query() + filter_by_year() — دعم "Martial Peak 2013"
  [✓] sort: [SEARCH_MATCH, SCORE_DESC] — صلة + تقييم
  [✓] smart_filter_results() مع nested_title_keys لـ AniList
  [✓] Short query guard
  [✓] Cache: search_cache TTL=1h, top10_cache TTL=2h
  [✓] try/except/finally + .get()
================================================================================
"""

from typing import List, Optional

from config import config
from core.cache import search_cache, top10_cache
from core.logger import get_logger
from core.utils import filter_by_year, parse_name_year_query, post_graphql, smart_filter_results, translate_if_arabic
from modules.manhua.constants import ANILIST_COUNTRY, ANILIST_FORMAT

logger = get_logger(__name__)

_URL = config.ANILIST_URL


# ─── GraphQL Queries ──────────────────────────────────────────────────────────

_SEARCH_QUERY = """
query ($search: String, $country: CountryCode, $perPage: Int) {
  Page(perPage: $perPage) {
    media(
      search: $search,
      type: MANGA,
      countryOfOrigin: $country,
      format_in: [MANGA, ONE_SHOT],
      sort: [SEARCH_MATCH, SCORE_DESC]
    ) {
      id
      siteUrl
      title { romaji english native }
      status
      chapters
      volumes
      startDate { year month day }
      endDate { year month day }
      averageScore
      popularity
      favourites
      trending
      genres
      tags { name rank isMediaSpoiler }
      coverImage { extraLarge large medium }
      description(asHtml: false)
      staff(sort: RELEVANCE, perPage: 3) {
        nodes { name { full } }
      }
      externalLinks { site url }
    }
  }
}
"""

_TOP_QUERY = """
query ($country: CountryCode, $perPage: Int) {
  Page(perPage: $perPage) {
    media(
      type: MANGA,
      countryOfOrigin: $country,
      format_in: [MANGA, ONE_SHOT],
      sort: POPULARITY_DESC
    ) {
      id
      siteUrl
      title { romaji english native }
      status
      chapters
      volumes
      startDate { year month day }
      endDate { year month day }
      averageScore
      popularity
      favourites
      trending
      genres
      tags { name rank isMediaSpoiler }
      coverImage { extraLarge large medium }
      description(asHtml: false)
      staff(sort: RELEVANCE, perPage: 3) {
        nodes { name { full } }
      }
      externalLinks { site url }
    }
  }
}
"""

_DETAIL_QUERY = """
query ($id: Int) {
  Media(id: $id, type: MANGA) {
    id
    siteUrl
    title { romaji english native }
    status
    chapters
    volumes
    startDate { year month day }
    endDate { year month day }
    averageScore
    popularity
    favourites
    trending
    genres
    tags { name rank isMediaSpoiler }
    coverImage { extraLarge large medium }
    description(asHtml: false)
    staff(sort: RELEVANCE, perPage: 5) {
      nodes { name { full } }
    }
    externalLinks { site url }
  }
}
"""


async def fetch_manhua_search(query: str, limit: int = 25) -> Optional[List[dict]]:
    """
    بحث عن مانها بالاسم عبر AniList GraphQL (countryOfOrigin=CN).

    [✓] name+year search: "Martial Peak 2013" → search="Martial Peak" + filter(2013)
    [✓] sort: [SEARCH_MATCH, SCORE_DESC] — صلة أعلى أولاً، ثم تقييم
    [✓] nested_title_keys: title.romaji, title.english, title.native
    [✓] Short query guard: ≤ 3 أحرف → perPage = 10
    [✓] Cache TTL = 1 ساعة
    [✓] try/except/finally + .get()

    Args:
        query: نص البحث من المستخدم.
        limit: العدد الأقصى للنتائج.

    Returns:
        قائمة مُفلترة من raw dicts (AniList format)، أو None عند الفشل.
    """
    clean_query = query.strip()
    if not clean_query:
        return []

    # ── [✓] ترجمة الاستعلام إذا كان بالعربية ───────────────────────────────
    translated_query = await translate_if_arabic(clean_query)

    # [✓] استخراج السنة من الاستعلام
    search_name, year_filter = parse_name_year_query(translated_query)

    cache_key = f"manhua_search:{clean_query.lower()}:{limit}"

    try:
        cached = await search_cache.get(cache_key)
        if cached is not None:
            logger.debug("manhua_search: cache hit for query='%s'", clean_query)
            return cached
    except Exception as exc:
        logger.warning("Cache read error (manhua_search): %s", exc)

    is_short = len(search_name) <= 3
    fetch_limit = min(10, limit) if is_short else min(limit, 25)

    variables = {
        "search":  search_name,
        "country": ANILIST_COUNTRY,   # "CN"
        "perPage": fetch_limit,
    }

    data = None
    try:
        data = await post_graphql(_URL, _SEARCH_QUERY, variables)
    except Exception as exc:
        logger.error(
            "fetch_manhua_search: exception for query='%s': %s", clean_query, exc,
            exc_info=True,
        )
        return None
    finally:
        pass

    if data is None:
        logger.error("fetch_manhua_search: GraphQL returned None for query='%s'", clean_query)
        return None

    raw_results: List[dict] = ((data.get("Page") or {}).get("media", [])) or []

    if not raw_results:
        return []

    # [✓] Year filter — AniList startDate.year
    if year_filter is not None:
        raw_results = filter_by_year(raw_results, year_filter)
        logger.debug(
            "fetch_manhua_search: year filter=%d, results=%d",
            year_filter, len(raw_results),
        )

    # [✓] Smart Filtering + 3-Tier Sort مع nested_title_keys
    filtered = smart_filter_results(
        raw_list=raw_results,
        query=search_name,
        title_key="title",
        nested_title_keys=["romaji", "english", "native"],
        threshold=0.4,
    )

    try:
        await search_cache.set(cache_key, filtered)
    except Exception as exc:
        logger.warning("Cache write error (manhua_search): %s", exc)

    logger.info(
        "fetch_manhua_search: %d/%d results for query='%s' (year=%s)",
        len(filtered), len(data.get("Page", {}).get("media", [])), clean_query, year_filter,
    )
    return filtered


async def fetch_manhua_by_id(anilist_id: int) -> Optional[dict]:
    """
    جلب التفاصيل الكاملة لمانها محددة بالـ AniList ID.

    [✓] Cache TTL = 1 ساعة
    [✓] try/except/finally + .get()

    Args:
        anilist_id: معرّف AniList.

    Returns:
        Raw manhua dict (AniList format)، أو None عند الفشل.
    """
    cache_key = f"manhua_detail:{anilist_id}"

    try:
        cached = await search_cache.get(cache_key)
        if cached is not None:
            return cached
    except Exception as exc:
        logger.warning("Cache read error (manhua_detail): %s", exc)

    data = None
    try:
        data = await post_graphql(_URL, _DETAIL_QUERY, {"id": anilist_id})
    except Exception as exc:
        logger.error(
            "fetch_manhua_by_id: exception for id=%d: %s", anilist_id, exc, exc_info=True
        )
        return None
    finally:
        pass

    if data is None:
        logger.error("fetch_manhua_by_id: GraphQL returned None for id=%d", anilist_id)
        return None

    result: dict = (data.get("Media") or {})
    if not result:
        logger.warning("fetch_manhua_by_id: empty Media for id=%d", anilist_id)
        return None

    try:
        await search_cache.set(cache_key, result)
    except Exception as exc:
        logger.warning("Cache write error (manhua_detail): %s", exc)

    return result


async def fetch_top_manhua(limit: int = 10) -> Optional[List[dict]]:
    """
    جلب قائمة أفضل المانها شهرةً من AniList (countryOfOrigin=CN).

    [✓] sort: POPULARITY_DESC — الأكثر متابعة أولاً
    [✓] Cache TTL = 2 ساعة
    [✓] try/except/finally + .get()

    Args:
        limit: عدد النتائج المطلوبة.

    Returns:
        قائمة raw dicts، أو None عند الفشل.
    """
    cache_key = f"manhua_top:{limit}"

    try:
        cached = await top10_cache.get(cache_key)
        if cached is not None:
            logger.debug("manhua_top: cache hit")
            return cached
    except Exception as exc:
        logger.warning("Cache read error (manhua_top): %s", exc)

    variables = {
        "country": ANILIST_COUNTRY,
        "perPage": min(limit, 25),
    }

    data = None
    try:
        data = await post_graphql(_URL, _TOP_QUERY, variables)
    except Exception as exc:
        logger.error("fetch_top_manhua: exception: %s", exc, exc_info=True)
        return None
    finally:
        pass

    if data is None:
        logger.error("fetch_top_manhua: GraphQL returned None")
        return None

    results: List[dict] = ((data.get("Page") or {}).get("media", []) or [])[:limit]

    try:
        await top10_cache.set(cache_key, results)
    except Exception as exc:
        logger.warning("Cache write error (manhua_top): %s", exc)

    logger.info("fetch_top_manhua: fetched %d entries", len(results))
    return results
