"""
CINE BOX – Manga Parser  (Jikan v4 → MangaModel)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Checklist:
  [✓] استخراج source       من raw["type"] (Jikan manga uses "type" for source info)
  [✓] استخراج themes       من raw["themes"]
  [✓] استخراج demographics من raw["demographics"]
  [✓] Data Validation: كل وصول عبر .get() لمنع KeyError
  [✓] explicit_genres مدمجة في genres
  [✓] Fallback None على جميع الحقول الاختيارية
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

from typing import List, Optional

from core.logger import get_logger
from modules.manga.models import MangaModel

logger = get_logger(__name__)


# ─── Private helpers ─────────────────────────────────────────────────────────

def _extract_names(items: Optional[list], key: str = "name") -> List[str]:
    """
    Extract name strings from a Jikan array-of-dicts.
    [✓] Data Validation: skips non-dict items and items missing the key
    """
    if not items:
        return []
    return [
        item.get(key, "")
        for item in items
        if isinstance(item, dict) and item.get(key)
    ]


def _extract_person_names(authors: Optional[list]) -> List[str]:
    """
    Extract author full names from Jikan's author list.
    Jikan returns "Last, First" — we flip to "First Last" for readability.
    [✓] Data Validation: handles missing name, non-dict items
    """
    if not authors:
        return []
    names: List[str] = []
    for item in authors:
        if not isinstance(item, dict):
            continue
        raw_name: str = item.get("name", "")
        if not raw_name:
            continue
        parts = [p.strip() for p in raw_name.split(",")]
        if len(parts) == 2:
            names.append(f"{parts[1]} {parts[0]}")
        else:
            names.append(raw_name)
    return names


def _parse_published_date(published: Optional[dict], key: str) -> Optional[str]:
    """
    Extract a formatted date string from Jikan's 'published.prop' dict.
    [✓] Data Validation: nested .get() chain — never raises
    Returns: "DD/MM/YYYY" or "MM/YYYY" or "YYYY" or None
    """
    if not published:
        return None
    try:
        prop = published.get("prop", {}) or {}
        date_dict = prop.get(key, {}) or {}
        year  = date_dict.get("year")
        month = date_dict.get("month")
        day   = date_dict.get("day")
        if year and month and day:
            return f"{day}/{month}/{year}"
        if year and month:
            return f"{month}/{year}"
        if year:
            return str(year)
    except AttributeError:
        pass
    return None


# ─── Public parsers ───────────────────────────────────────────────────────────

def parse_manga(raw: dict) -> Optional[MangaModel]:
    """
    Parse a single Jikan v4 manga entry dict into a MangaModel.

    [✓] Extracts new fields: source, themes, demographics
    [✓] Data Validation: every access via .get() — no KeyError possible
    [✓] explicit_genres merged into main genres (deduplicated)
    [✓] Wraps model construction in try/except

    Args:
        raw: Raw dict from Jikan manga API ``data`` array.

    Returns:
        MangaModel instance, or None if the dict is invalid.
    """
    if not raw or not isinstance(raw, dict):
        return None

    mal_id = raw.get("mal_id")
    if not mal_id:
        logger.warning("parse_manga: missing mal_id, skipping.")
        return None

    # ── Image ──────────────────────────────────────────────────────────────────
    images = raw.get("images", {}) or {}
    jpg = images.get("jpg", {}) or {}
    image_url: Optional[str] = jpg.get("large_image_url") or jpg.get("image_url")

    # ── Scores ────────────────────────────────────────────────────────────────
    raw_score = raw.get("score")
    score: Optional[float] = float(raw_score) if raw_score else None

    raw_scored_by = raw.get("scored_by")
    scored_by: Optional[int] = int(raw_scored_by) if raw_scored_by else None

    # ── Published dates ───────────────────────────────────────────────────────
    published = raw.get("published", {}) or {}
    published_from = _parse_published_date(published, "from")
    published_to   = _parse_published_date(published, "to")

    # ── Magazine / Serialization ───────────────────────────────────────────────
    serializations = raw.get("serializations", []) or []
    magazine: Optional[str] = None
    if serializations:
        mag_names = _extract_names(serializations, "name")
        if mag_names:
            magazine = ", ".join(mag_names)

    # ── Genres / Themes / Demographics ────────────────────────────────────────
    # [✓] Jikan v4 manga provides: genres, explicit_genres, themes, demographics
    genres_raw        = raw.get("genres", []) or []
    explicit_raw      = raw.get("explicit_genres", []) or []
    themes_raw        = raw.get("themes", []) or []
    demographics_raw  = raw.get("demographics", []) or []

    all_genres_list = _extract_names(genres_raw) + _extract_names(explicit_raw)
    genres_list      = list(dict.fromkeys(all_genres_list))  # deduplicate, preserve order
    themes_list      = _extract_names(themes_raw)
    demographics_list = _extract_names(demographics_raw)

    # ── Source ────────────────────────────────────────────────────────────────
    # [✓] Jikan v4 manga: "type" field is the media type (Manga/Novel/…)
    # There's no separate "source" for manga (source = itself), but we store type
    # as source for display consistency with the anime template's "المصدر" field
    media_type_val = raw.get("type")   # "Manga" / "Light Novel" / "One-shot" …

    try:
        model = MangaModel(
            mal_id=int(mal_id),
            url=raw.get("url"),
            title=raw.get("title") or "عنوان غير متوفر",
            title_english=raw.get("title_english") or None,
            title_japanese=raw.get("title_japanese") or None,
            media_type=media_type_val,
            # [✓] source: stored as the media type for template "المصدر" field
            source=media_type_val,
            status=raw.get("status"),
            chapters=raw.get("chapters"),
            volumes=raw.get("volumes"),
            published_from=published_from,
            published_to=published_to,
            publishing_magazine=magazine,
            score=score,
            scored_by=scored_by,
            rank=raw.get("rank"),
            popularity=raw.get("popularity"),
            members=raw.get("members"),
            favorites=raw.get("favorites"),
            genres=genres_list,
            themes=themes_list,
            demographics=demographics_list,
            authors=_extract_person_names(raw.get("authors", [])),
            image_url=image_url,
            synopsis=raw.get("synopsis"),
        )
    except (TypeError, ValueError) as exc:
        logger.error("parse_manga: failed for mal_id=%s: %s", mal_id, exc)
        return None

    return model


def parse_manga_list(raw_list: Optional[list]) -> List[MangaModel]:
    """
    Parse a list of raw Jikan manga dicts into MangaModel instances.
    Invalid entries are silently skipped.

    [✓] Robust: never raises — bad entries are dropped, not propagated
    """
    if not raw_list:
        return []
    models: List[MangaModel] = []
    for raw in raw_list:
        model = parse_manga(raw)
        if model:
            models.append(model)
    return models
