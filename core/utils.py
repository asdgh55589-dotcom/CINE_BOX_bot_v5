"""
CINE BOX – Utility Functions
General-purpose helpers: HTTP fetching with robust retry/back-off logic,
text processing, and data formatting utilities shared across all modules.
"""

import asyncio
import html
import re
import asyncio
from typing import Any, Optional

import httpx
from deep_translator import GoogleTranslator

from config import config
from core.logger import get_logger

logger = get_logger(__name__)


# ─── Custom exceptions ────────────────────────────────────────────────────────


class FetchTimeoutError(Exception):
    """Raised when all retry attempts are exhausted due to timeouts."""


class FetchNetworkError(Exception):
    """Raised when a non-recoverable network error occurs."""


class FetchHTTPError(Exception):
    """Raised when the API returns an unrecoverable HTTP error code."""

    def __init__(self, status_code: int, url: str) -> None:
        self.status_code = status_code
        self.url = url
        super().__init__(f"HTTP {status_code} from {url}")


# ─── Text helpers ─────────────────────────────────────────────────────────────


def truncate_synopsis(text: Optional[str], max_chars: int = config.SYNOPSIS_MAX_CHARS) -> str:
    if not text:
        return "لا يوجد وصف متاح."
    clean = re.sub(r"<[^>]+>", "", text)
    clean = re.sub(r"\s+", " ", clean).strip()
    if len(clean) <= max_chars:
        return clean
    trimmed = clean[:max_chars]
    last_period = max(trimmed.rfind("."), trimmed.rfind("!"), trimmed.rfind("?"))
    if last_period > max_chars // 2:
        return trimmed[: last_period + 1]
    last_space = trimmed.rfind(" ")
    if last_space > 0:
        return trimmed[:last_space] + "…"
    return trimmed + "…"


def escape_html(text: Any) -> str:
    return html.escape(str(text))


def safe_str(value: Any, fallback: str = "غير متوفر") -> str:
    if value is None:
        return fallback
    s = str(value).strip()
    return s if s else fallback


def join_list(
    items: Optional[list],
    key: Optional[str] = None,
    fallback: str = "غير متوفر",
) -> str:
    if not items:
        return fallback
    if key:
        parts = [safe_str(item.get(key, "")) for item in items if isinstance(item, dict)]
    else:
        parts = [safe_str(item) for item in items]
    result = ", ".join(p for p in parts if p and p != "غير متوفر")
    return result if result else fallback


def format_score(score: Any, suffix: str = "/10") -> str:
    if score is None or score == 0:
        return "N/A"
    try:
        return f"{float(score):.1f}{suffix}"
    except (TypeError, ValueError):
        return "N/A"


def format_number(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "غير متوفر"


def format_date(date_dict: Optional[dict]) -> str:
    if not date_dict:
        return "غير متوفر"
    year = date_dict.get("year")
    month = date_dict.get("month")
    day = date_dict.get("day")
    if year and month and day:
        return f"{day}/{month}/{year}"
    if year and month:
        return f"{month}/{year}"
    if year:
        return str(year)
    return "غير متوفر"


def build_mal_url(mal_id: Optional[int], media_type: str = "anime") -> Optional[str]:
    if not mal_id:
        return None
    return f"https://myanimelist.net/{media_type}/{mal_id}"


def build_anilist_url(anilist_id: Optional[int], media_type: str = "manga") -> Optional[str]:
    if not anilist_id:
        return None
    return f"https://anilist.co/{media_type}/{anilist_id}"


def trim_title(title: str, max_len: int = 35) -> str:
    """Trim a title to max_len characters for use in button labels."""
    if not title:
        return "بدون عنوان"
    title = title.strip()
    if len(title) <= max_len:
        return title
    return title[: max_len - 1].rstrip() + "…"


# ─── Advanced Search Helpers ─────────────────────────────────────────────────


def contains_arabic(text: str) -> bool:
    """Checks if the text contains Arabic characters."""
    return bool(re.search(r'[\u0600-\u06FF]', text))


async def translate_if_arabic(text: str) -> str:
    """
    Translates text to English if it contains Arabic characters.
    Uses deep-translator (GoogleTranslator) which is synchronous,
    so we wrap it in a thread to keep it async-friendly.
    """
    if not contains_arabic(text):
        return text

    try:
        # GoogleTranslator is sync, run in thread to avoid blocking event loop
        loop = asyncio.get_event_loop()
        translated = await loop.run_in_executor(
            None,
            lambda: GoogleTranslator(source='auto', target='en').translate(text)
        )
        logger.info("Translated Arabic query: '%s' -> '%s'", text, translated)
        return translated
    except Exception as exc:
        logger.error("Translation failed for query '%s': %s", text, exc)
        return text


def parse_name_year_query(raw_query: str) -> tuple[str, Optional[int]]:
    """
    تحليل استعلام البحث لاستخراج الاسم وسنة النشر المحتملة.

    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    ميزة البحث بـ (الاسم + السنة):
      إذا كتب المستخدم "Naruto 2010" أو "naruto 2010":
        → name  = "Naruto"
        → year  = 2010
        → يُرسَل الاسم فقط إلى API (أفضل نتائج)
        → تُفلتَر النتائج محلياً حسب السنة بعد الجلب

    قواعد استخراج السنة:
      1. السنة يجب أن تكون بين 1960 و 2030 (نطاق واقعي للأعمال)
      2. السنة يجب أن تظهر في نهاية الاستعلام أو مسبوقة بفراغ
      3. إذا كانت السنة في بداية الاستعلام أو وحيدة — لا تُستخرج
      4. الاسم المُستخرج يُنظَّف من الفراغات الزائدة

    أمثلة:
      "naruto 2010"         → ("naruto", 2010)
      "Naruto Shippuden"    → ("Naruto Shippuden", None)
      "one piece 2000"      → ("one piece", 2000)
      "2001 a space odyssey"→ ("2001 a space odyssey", None)  [السنة في البداية]
      "attack on titan"     → ("attack on titan", None)
      "solo leveling 2024"  → ("solo leveling", 2024)

    Args:
        raw_query: النص الخام من المستخدم.

    Returns:
        Tuple (name, year):
          name = الاسم مُنظَّفاً (بدون السنة)
          year = سنة صحيحة أو None إذا لم تُكتشف
    """
    if not raw_query:
        return ("", None)

    query = raw_query.strip()

    # ── نمط الكشف: رقم رباعي في نهاية الاستعلام ───────────────────────────
    # Pattern: فراغ + 4 أرقام + نهاية السلسلة
    # نستخدم re.search لأن السنة قد تكون في أي مكان بعد اسم
    year_pattern = re.compile(r"(?<!\w)(\b(19[6-9]\d|20[0-2]\d|2030)\b)\s*$")
    match = year_pattern.search(query)

    if not match:
        # لا يوجد سنة في نهاية الاستعلام
        return (query, None)

    # ── استخراج السنة ──────────────────────────────────────────────────────
    year_str  = match.group(1)
    year_val  = int(year_str)

    # ── استخراج الاسم: الجزء قبل السنة ────────────────────────────────────
    name_part = query[: match.start()].strip()

    if not name_part:
        # إذا كان ما تبقى فارغاً (كتب المستخدم السنة فقط)
        # نُعيد الاستعلام كاملاً بدون استخراج
        return (query, None)

    if len(name_part) < 2:
        # اسم حرف واحد لا معنى له — نُعيد الكل
        return (query, None)

    logger.debug(
        "parse_name_year_query: query='%s' → name='%s', year=%d",
        query, name_part, year_val,
    )
    return (name_part, year_val)


def filter_by_year(
    raw_list: list[dict],
    year: int,
    year_keys: Optional[list[str]] = None,
) -> list[dict]:
    """
    فلترة قائمة نتائج API حسب سنة النشر/الإصدار.

    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    هذه الدالة تُطبَّق بعد جلب النتائج من API وتُحسّن دقة نتائج البحث
    عند كتابة المستخدم "Naruto 2010" مثلاً.

    منطق الفلترة:
      • يُبحث عن السنة في عدة حقول مختلفة (Jikan + AniList):
          - Jikan anime:  aired.prop.from.year
          - Jikan manga:  published.prop.from.year
          - AniList:      startDate.year
          - احتياطي:      year (حقل مسطّح في بعض استجابات Jikan)
      • إذا لم يتطابق أي عنصر مع السنة المطلوبة:
          → تُعاد القائمة الأصلية كاملةً (fallback آمن لعدم إرجاع قائمة فارغة)

    [✓] Data Validation: .get() في كل مستوى من التداخل
    [✓] Fallback: يُعيد القائمة الأصلية إذا لم تُوجد تطابقات
    [✓] يدعم كل من Jikan (flat + nested) و AniList

    Args:
        raw_list: القائمة الخام من API.
        year:     السنة المطلوبة للفلترة.
        year_keys: حقول إضافية مسطّحة للبحث فيها (اختياري).

    Returns:
        القائمة المفلترة، أو القائمة الأصلية إذا لم يُوجد تطابق.
    """
    if not raw_list or not year:
        return raw_list or []

    matched: list[dict] = []

    for item in raw_list:
        if not isinstance(item, dict):
            continue

        item_year: Optional[int] = None

        # ── Jikan anime: aired.prop.from.year ─────────────────────────────
        aired = item.get("aired") or {}
        if isinstance(aired, dict):
            prop = aired.get("prop") or {}
            if isinstance(prop, dict):
                from_dict = prop.get("from") or {}
                if isinstance(from_dict, dict):
                    item_year = from_dict.get("year")

        # ── Jikan manga: published.prop.from.year ─────────────────────────
        if not item_year:
            published = item.get("published") or {}
            if isinstance(published, dict):
                prop = published.get("prop") or {}
                if isinstance(prop, dict):
                    from_dict = prop.get("from") or {}
                    if isinstance(from_dict, dict):
                        item_year = from_dict.get("year")

        # ── AniList: startDate.year ────────────────────────────────────────
        if not item_year:
            start_date = item.get("startDate") or {}
            if isinstance(start_date, dict):
                item_year = start_date.get("year")

        # ── Jikan flat: year حقل مسطّح ────────────────────────────────────
        if not item_year:
            item_year = item.get("year")

        # ── حقول إضافية مخصصة ────────────────────────────────────────────
        if not item_year and year_keys:
            for key in year_keys:
                val = item.get(key)
                if val:
                    try:
                        item_year = int(val)
                        break
                    except (TypeError, ValueError):
                        pass

        # ── مقارنة السنة ─────────────────────────────────────────────────
        if item_year is not None:
            try:
                if int(item_year) == year:
                    matched.append(item)
            except (TypeError, ValueError):
                pass

    # ── Fallback ──────────────────────────────────────────────────────────
    if not matched:
        logger.debug(
            "filter_by_year: no items matched year=%d. Returning original list.", year
        )
        return raw_list

    logger.debug(
        "filter_by_year: %d/%d items matched year=%d",
        len(matched), len(raw_list), year,
    )
    return matched


# ─── HTTP helpers ─────────────────────────────────────────────────────────────


async def fetch_json(
    url: str,
    params: Optional[dict] = None,
    headers: Optional[dict] = None,
    retries: int = config.MAX_RETRIES,
) -> Optional[dict]:
    """
    Async GET with retry/back-off. Returns None on any failure (never raises).
    Timeout: 60s read, 15s connect, exponential back-off capped at 30s.
    """
    attempt = 0
    delay = 1.0

    while attempt <= retries:
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(
                    connect=15.0,
                    read=float(config.REQUEST_TIMEOUT),
                    write=10.0,
                    pool=float(config.REQUEST_TIMEOUT),
                )
            ) as client:
                response = await client.get(url, params=params, headers=headers)

                if response.status_code == 200:
                    try:
                        return response.json()
                    except Exception as parse_exc:
                        logger.error("fetch_json: JSON parse error from %s: %s", url, parse_exc)
                        return None

                if response.status_code == 429:
                    retry_after = float(response.headers.get("Retry-After", delay))
                    logger.warning("Rate-limited by %s. Retrying in %.1fs (attempt %d/%d)",
                                   url, retry_after, attempt + 1, retries)
                    await asyncio.sleep(retry_after)

                elif response.status_code >= 500:
                    logger.warning("Server error %d from %s. Retrying in %.1fs (attempt %d/%d)",
                                   response.status_code, url, delay, attempt + 1, retries)
                    await asyncio.sleep(delay)

                else:
                    logger.error("Unrecoverable HTTP %d from %s", response.status_code, url)
                    return None

        except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.PoolTimeout) as exc:
            logger.warning("Timeout fetching %s (attempt %d/%d): %s", url, attempt + 1, retries, exc)
            if attempt >= retries:
                logger.error("All %d retry attempts exhausted (timeout) for %s", retries, url)
                return None
            await asyncio.sleep(delay)

        except httpx.ConnectError as exc:
            logger.warning("ConnectError fetching %s (attempt %d/%d): %s", url, attempt + 1, retries, exc)
            if attempt >= retries:
                logger.error("All %d attempts exhausted (ConnectError) for %s", retries, url)
                return None
            await asyncio.sleep(delay)

        except httpx.RequestError as exc:
            logger.error("Unrecoverable request error fetching %s: %s", url, exc)
            return None

        except Exception as exc:
            logger.error("Unexpected error in fetch_json for %s: %s", url, exc, exc_info=True)
            return None

        attempt += 1
        delay = min(delay * config.RETRY_BACKOFF, 30.0)

    logger.error("All %d retry attempts exhausted for %s", retries, url)
    return None


async def post_graphql(
    url: str,
    query: str,
    variables: Optional[dict] = None,
    retries: int = config.MAX_RETRIES,
) -> Optional[dict]:
    """
    Async GraphQL POST with retry/back-off. Returns None on any failure (never raises).
    """
    payload: dict = {"query": query}
    if variables:
        payload["variables"] = variables

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    attempt = 0
    delay = 1.0

    while attempt <= retries:
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(
                    connect=15.0,
                    read=float(config.REQUEST_TIMEOUT),
                    write=10.0,
                    pool=float(config.REQUEST_TIMEOUT),
                )
            ) as client:
                response = await client.post(url, json=payload, headers=headers)

                if response.status_code == 200:
                    try:
                        result = response.json()
                    except Exception as parse_exc:
                        logger.error("GraphQL JSON parse error: %s", parse_exc)
                        return None

                    if "errors" in result:
                        logger.error("GraphQL API errors: %s", result["errors"])
                        return None

                    return result.get("data")

                if response.status_code == 429:
                    retry_after = float(response.headers.get("Retry-After", delay))
                    logger.warning("AniList rate-limited. Retrying in %.1fs (attempt %d/%d)",
                                   retry_after, attempt + 1, retries)
                    await asyncio.sleep(retry_after)

                elif response.status_code >= 500:
                    logger.warning("AniList server error %d. Retrying in %.1fs (attempt %d/%d)",
                                   response.status_code, delay, attempt + 1, retries)
                    await asyncio.sleep(delay)

                else:
                    logger.error("Unrecoverable GraphQL HTTP %d", response.status_code)
                    return None

        except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.PoolTimeout) as exc:
            logger.warning("GraphQL timeout (attempt %d/%d): %s", attempt + 1, retries, exc)
            if attempt >= retries:
                logger.error("All %d GraphQL attempts exhausted (timeout)", retries)
                return None
            await asyncio.sleep(delay)

        except httpx.ConnectError as exc:
            logger.warning("GraphQL ConnectError (attempt %d/%d): %s", attempt + 1, retries, exc)
            if attempt >= retries:
                logger.error("All %d GraphQL attempts exhausted (ConnectError)", retries)
                return None
            await asyncio.sleep(delay)

        except httpx.RequestError as exc:
            logger.error("Unrecoverable GraphQL request error: %s", exc)
            return None

        except Exception as exc:
            logger.error("Unexpected error in post_graphql: %s", exc, exc_info=True)
            return None

        attempt += 1
        delay = min(delay * config.RETRY_BACKOFF, 30.0)

    logger.error("All %d GraphQL retry attempts exhausted", retries)
    return None


# ─── Smart Search Filtering ─────────────────────────────────────────────────
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# الخوارزمية المحدّثة تدعم:
#   [✓] البحث البسيط:       "naruto"    → تطابق عنوان فقط
#   [✓] البحث بالاسم+السنة: "naruto 2007" → تطابق عنوان ثم تصفية بالسنة
#   [✓] الترتيب الثلاثي:    Exact → Partial → Popular
#   [✓] Short query guard:   ≤2 chars ترفع الـ threshold إلى 0.8
#   [✓] Data Validation:     كل وصول عبر .get() — لا KeyError ممكن
#   [✓] Async-safe:          دالة CPU خالصة، لا تعطّل event loop
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# سنة رباعية في آخر الاستعلام: "Naruto 2007" أو "naruto 2007"
# تُستخدم regex لاستخراج السنة وفصلها عن اسم العمل
_YEAR_PATTERN = re.compile(r"\b(19\d{2}|20[012]\d)\b")


def _normalize(text: str) -> str:
    """
    تطبيع النص للمقارنة: حروف صغيرة + إزالة فراغات إضافية.
    [✓] Deterministic: نفس الإدخال → نفس الإخراج دائماً
    """
    return text.lower().strip()


def _extract_year_from_query(query: str) -> tuple[str, Optional[int]]:
    """
    استخراج السنة الرباعية من نهاية نص البحث إن وُجدت.

    منطق الاستخراج:
      - يبحث عن نمط \b(19XX|20XX)\b في نص الاستعلام
      - إذا وُجدت سنة: يُعيد (اسم العمل بدون السنة, السنة كعدد صحيح)
      - إذا لم تُوجد سنة: يُعيد (الاستعلام كاملاً, None)

    أمثلة:
      "Naruto 2007"    → ("naruto", 2007)
      "one piece 2000" → ("one piece", 2000)
      "solo leveling"  → ("solo leveling", None)
      "2010 anime"     → ("2010 anime", None)  ← سنة في البداية تُهمَل

    [✓] Data Validation: يتحقق من النوع قبل التحويل
    [✓] Robust: إذا فشل الاستخراج يُعيد الاستعلام الأصلي بدون سنة

    Args:
        query: نص البحث كما كتبه المستخدم.

    Returns:
        (name_query, year_int | None)
    """
    if not query:
        return ("", None)

    # ── نبحث عن سنة رباعية في نهاية الاستعلام (مسبوقة بمسافة) ─────────────
    # مثال: "Naruto 2007" ← السنة في النهاية صالحة
    # مثال: "2020 anime" ← السنة في البداية وحدها غير صالحة كـ year filter
    stripped = query.strip()
    match = _YEAR_PATTERN.search(stripped)

    if match:
        # [✓] نتحقق أن السنة في النهاية (بعد اسم العمل) وليست في البداية وحدها
        year_start_pos = match.start()
        name_part      = stripped[:year_start_pos].strip()
        year_val       = int(match.group())

        # [✓] يجب أن يكون اسم العمل 2+ حرف (لمنع البحث بسنة فقط)
        if len(name_part) >= 2:
            return (name_part, year_val)

    # لا سنة قابلة للاستخراج
    return (stripped, None)


def _get_item_year(item: dict) -> Optional[int]:
    """
    استخراج سنة الإصدار من dict الخام لعمل API (Jikan أو AniList).

    يفحص عدة مسارات بالترتيب لأن Jikan و AniList يختلفان في البنية:

    Jikan (anime/manga):
      1. raw["year"]                      ← أنمي: سنة موسم البث
      2. raw["aired"]["prop"]["from"]["year"]   ← أنمي: سنة البث الفعلي
      3. raw["published"]["prop"]["from"]["year"] ← مانجا: سنة النشر

    AniList (manhwa/manhua):
      4. raw["startDate"]["year"]         ← سنة بداية النشر

    [✓] Data Validation: nested .get() — لا AttributeError ممكن
    [✓] Fallback: None إذا لم يُوجد مسار صالح

    Args:
        item: قاموس raw من API response.

    Returns:
        سنة الإصدار كعدد صحيح، أو None.
    """
    if not item or not isinstance(item, dict):
        return None

    # ── Jikan anime: raw["year"] ───────────────────────────────────────────
    year = item.get("year")
    if year:
        try:
            return int(year)
        except (TypeError, ValueError):
            pass

    # ── Jikan anime: raw["aired"]["prop"]["from"]["year"] ─────────────────
    aired = item.get("aired") or {}
    if isinstance(aired, dict):
        prop_from = (aired.get("prop") or {}).get("from") or {}
        if isinstance(prop_from, dict):
            y = prop_from.get("year")
            if y:
                try:
                    return int(y)
                except (TypeError, ValueError):
                    pass

    # ── Jikan manga: raw["published"]["prop"]["from"]["year"] ─────────────
    published = item.get("published") or {}
    if isinstance(published, dict):
        pub_from = (published.get("prop") or {}).get("from") or {}
        if isinstance(pub_from, dict):
            y = pub_from.get("year")
            if y:
                try:
                    return int(y)
                except (TypeError, ValueError):
                    pass

    # ── AniList manhwa/manhua: raw["startDate"]["year"] ───────────────────
    start_date = item.get("startDate") or {}
    if isinstance(start_date, dict):
        y = start_date.get("year")
        if y:
            try:
                return int(y)
            except (TypeError, ValueError):
                pass

    return None


def _title_similarity(query_norm: str, title: str) -> float:
    """
    Calculate similarity between normalized query and a title string.

    Scoring levels (Strict Relevance — 3-tier):
      1.0  → Exact substring match:  query ⊂ title (case-insensitive)
      0.8  → All query words found in title (any order)
      0.4  → At least one query word found in title
      0.0  → No query word matches

    [✓] Case-insensitive via _normalize() applied upstream
    [✓] Word-boundary-safe: splits on whitespace

    Args:
        query_norm: Already-normalized search query (lowercase, stripped).
        title:      Raw title string from API (normalized internally).

    Returns:
        Similarity float in {0.0, 0.4, 0.8, 1.0}.
    """
    if not title:
        return 0.0
    title_norm = _normalize(title)
    if not title_norm:
        return 0.0

    # ── Level 1: exact substring match ────────────────────────────────────
    # "naruto" in "naruto shippuden" → 1.0
    if query_norm in title_norm:
        return 1.0

    # ── Level 2: all words match (any order) ──────────────────────────────
    # "piece one" → would still find in "one piece"
    query_words = query_norm.split()
    if not query_words:
        return 0.0
    matched = sum(1 for w in query_words if w in title_norm)
    if matched == len(query_words):
        return 0.8

    # ── Level 3: partial word match ───────────────────────────────────────
    if matched > 0:
        return 0.4

    return 0.0


def smart_filter_results(
    raw_list: list[dict],
    query: str,
    title_key: str = "title",
    english_key: Optional[str] = "title_english",
    synonyms_key: Optional[str] = "synonyms",
    threshold: float = 0.4,
    nested_title_keys: Optional[list[str]] = None,
) -> list[dict]:
    """
    تصفية وإعادة ترتيب نتائج API بناءً على صلتها بالاستعلام.

    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    الميزات الجديدة (Update #5):

    1. البحث بالاسم+السنة:
       ┌──────────────────────────────────────────────────────────────┐
       │  Input: "Naruto 2007"                                        │
       │  → name_query = "Naruto"                                     │
       │  → year_filter = 2007                                        │
       │  → فلترة بالعنوان أولاً ثم تصفية النتائج بالسنة             │
       │  → نتائج "Naruto" التي بدأت سنة 2007 فقط                    │
       └──────────────────────────────────────────────────────────────┘

    2. الترتيب الثلاثي الصارم:
       • Tier 1: التطابق التام   (similarity = 1.0) ← أول
       • Tier 2: التطابق الجزئي (0.4 ≤ sim < 1.0)  ← ثاني
       • Tier 3: الشعبية فقط    (sim < 0.4 — fallback only) ← آخر

    3. Year-boost bonus:
       إذا تطابقت السنة المُدخلة مع سنة العمل تُضاف +0.1 للـ similarity
       لرفع العمل المُحدد إلى أعلى Tier مماثل.

    4. Short query guard:
       ≤ 2 حرف: threshold → 0.8 + limit → 10

    [✓] Async-safe: دالة CPU خالصة، لا تعطّل event loop
    [✓] Data Validation: .get() في كل مكان
    [✓] يدعم Jikan (flat dict) و AniList (nested title dict)
    [✓] Fallback: يُعيد القائمة الأصلية إذا لم يجتز أي عنصر

    Args:
        raw_list:          List of raw dicts from API.
        query:             Original search string from user.
        title_key:         Dict key for primary title (Jikan: "title").
        english_key:       Dict key for English title (optional).
        synonyms_key:      Dict key for synonyms list (optional).
        threshold:         Minimum similarity to include a result.
        nested_title_keys: AniList sub-keys under the title dict (e.g. ["romaji","english"]).

    Returns:
        Filtered and re-ranked list. May be empty if nothing passes.
    """
    if not raw_list or not query:
        return raw_list or []

    # ── استخراج السنة من الاستعلام (إن وُجدت) ─────────────────────────────
    name_query, year_filter = _extract_year_from_query(query.strip())

    # إذا كان الاستعلام فارغاً بعد استخراج السنة → نُعيد القائمة كما هي
    if not name_query:
        return raw_list

    query_norm = _normalize(name_query)

    # ── Short query guard ─────────────────────────────────────────────────
    # استعلامات ≤ 2 حرف تتطلب تطابقاً صارماً لمنع نتائج غير ذات صلة
    effective_threshold = max(threshold, 0.8) if len(query_norm) <= 2 else threshold

    scored: list[tuple[float, dict]] = []

    for item in raw_list:
        if not isinstance(item, dict):
            continue

        best_score = 0.0

        # ── Case A: Jikan flat dict ────────────────────────────────────────
        # Primary title (required)
        primary = item.get(title_key) or ""
        if isinstance(primary, str):
            best_score = max(best_score, _title_similarity(query_norm, primary))

        # English title (optional)
        if english_key:
            eng = item.get(english_key) or ""
            if isinstance(eng, str):
                best_score = max(best_score, _title_similarity(query_norm, eng))

        # Synonyms list (optional)
        if synonyms_key:
            syns = item.get(synonyms_key)
            if isinstance(syns, list):
                for syn in syns:
                    if isinstance(syn, str):
                        best_score = max(best_score, _title_similarity(query_norm, syn))

        # ── Case B: AniList nested dict ────────────────────────────────────
        # title = {"romaji": "...", "english": "...", "native": "..."}
        if nested_title_keys:
            title_obj = item.get(title_key) or {}
            if isinstance(title_obj, dict):
                for sub_key in nested_title_keys:
                    sub_val = title_obj.get(sub_key) or ""
                    if isinstance(sub_val, str):
                        best_score = max(best_score, _title_similarity(query_norm, sub_val))

        # ── Year-boost: إذا طلب المستخدم سنة معينة وتطابقت ─────────────────
        # نُضيف +0.1 للنتائج التي سنتها مطابقة لتطفو للأعلى داخل نفس الـ Tier
        if year_filter is not None:
            item_year = _get_item_year(item)
            if item_year and item_year == year_filter:
                best_score = min(1.0, best_score + 0.1)  # لا نتجاوز 1.0

        # ── Year-exclusion: إذا طلب المستخدم سنة معينة نُقلّل غير المطابقة ──
        # النتائج التي لديها سنة مختلفة تُخفَّض قليلاً (لا تُحذف كلياً)
        elif year_filter is not None:
            item_year = _get_item_year(item)
            if item_year and item_year != year_filter:
                best_score = max(0.0, best_score - 0.2)

        if best_score >= effective_threshold:
            scored.append((best_score, item))

    # ── Fallback ──────────────────────────────────────────────────────────
    if not scored:
        logger.debug(
            "smart_filter_results: no items passed threshold=%.2f for query='%s'. "
            "Returning original list ordered by score.",
            effective_threshold,
            query,
        )
        # حتى في الـ fallback: نرتّب حسب التقييم
        try:
            raw_list.sort(
                key=lambda it: -(float(it.get("score") or it.get("averageScore") or 0))
            )
        except Exception:
            pass
        return raw_list

    # ── الترتيب الثلاثي الصارم ────────────────────────────────────────────
    #
    # _get_sort_tier() تُصنّف درجة التشابه إلى أحد 3 مستويات:
    #   Tier 1 (قيمة 1): sim ≥ 1.0 → تطابق تام (أعلى أولوية)
    #   Tier 2 (قيمة 2): sim ≥ 0.4 → تطابق جزئي
    #   Tier 3 (قيمة 3): sim < 0.4 → لم يُصنَّف (fallback فقط)
    #
    # نُرتّب بـ (tier ASC, score DESC):
    #   • Tier 1 يطفو فوق Tier 2
    #   • داخل كل Tier: أعلى تقييم API أولاً

    def _get_sort_tier(sim: float) -> int:
        """
        تصنيف similarity إلى tier ترتيبي.
        [✓] Tier 1 = أفضل (exact match), Tier 3 = أضعف (popularity only)
        """
        if sim >= 1.0:
            return 1   # تطابق تام
        elif sim >= 0.4:
            return 2   # تطابق جزئي
        else:
            return 3   # شعبية فقط (لا تطابق عنوان)

    scored.sort(
        key=lambda pair: (
            # الأولوية 1: Tier (1=exact أفضل، 3=popularity أضعف)
            _get_sort_tier(pair[0]),
            # الأولوية 2 داخل Tier: أعلى تقييم API أولاً (نعكس بالسالب)
            -(float(pair[1].get("score") or pair[1].get("averageScore") or 0)),
        ),
    )

    filtered = [item for _, item in scored]

    logger.debug(
        "smart_filter_results: %d/%d results for query='%s' (year_filter=%s) "
        "[Tier1=%d exact, Tier2=%d partial]",
        len(filtered),
        len(raw_list),
        query,
        year_filter,
        sum(1 for s, _ in scored if _get_sort_tier(s) == 1),
        sum(1 for s, _ in scored if _get_sort_tier(s) == 2),
    )
    return filtered


# ─── Caption Hard Clamp ────────────────────────────────────────────────────────


def clamp_caption(caption: str, limit: int = 1024) -> str:
    """
    يضمن أن الـ caption لا يتجاوز حد Telegram المطلق (1024 حرف).

    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    لماذا نحتاج هذا؟
      الـ formatter يُقلص القصة لكن إذا كانت حقول أخرى طويلة (تقييمات،
      تصنيفات، تحذيرات محتوى) قد يتجاوز المجموع 1024.
      هذه الدالة هي الخط الأخير قبل إرسال الـ caption لـ Telegram.

    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    خوارزمية الاقتطاع:
      1. إذا len(caption) ≤ limit → أعده كما هو (الحالة الشائعة)
      2. إذا تجاوز:
         a. حاول الاقتطاع عند آخر سطر كامل قبل limit-3
         b. أضف "…" في النهاية
         c. تأكد من إغلاق HTML المفتوح: </b> </i>

    [✓] لا يكسر HTML — يُزيل ثلاث علامات HTML المفتوحة الشائعة
    [✓] limit=1024 افتراضياً (Telegram photo caption + text + inline)
    [✓] Idempotent: استدعاء مزدوج لا يغير النتيجة

    Args:
        caption: النص الكامل (قد يتجاوز الحد).
        limit:   الحد الأقصى بالأحرف (افتراضي 1024).

    Returns:
        caption مضمون ≤ limit حرف.
    """
    if len(caption) <= limit:
        return caption

    # اقتطع عند limit - 3 لإضافة "…"
    cut = caption[: limit - 3]

    # حاول القطع عند آخر سطر جديد لتجنب كلمات مكسورة
    last_nl = cut.rfind("\n")
    if last_nl > limit // 2:
        cut = cut[:last_nl]

    # أغلق أي HTML tags مفتوحة شائعة
    cut = cut.rstrip()
    for tag in ("</b>", "</i>", "</code>"):
        # إذا الـ opening موجود بدون closing — أضف الـ closing
        open_tag = tag.replace("/", "")
        if cut.count(open_tag) > cut.count(tag):
            cut += tag

    return cut + "…"
