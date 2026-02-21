"""
CINE BOX – Anime Parser  (Jikan v4 → AnimeModel)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Checklist:
  [✓] استخراج themes         من raw["themes"] (Jikan v4)
  [✓] استخراج demographics   من raw["demographics"]
  [✓] استخراج season         من raw["season"]
  [✓] استخراج season_year    من raw["year"]
  [✓] استخراج broadcast_day  من raw["broadcast"]["day"]
  [✓] Data Validation: كل وصول عبر .get() لمنع KeyError
  [✓] Fallback None على جميع الحقول الاختيارية
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

from typing import List, Optional

from core.logger import get_logger
from modules.anime.models import AnimeModel

logger = get_logger(__name__)


# ─── Private helpers ─────────────────────────────────────────────────────────

def _extract_names(items: Optional[list], key: str = "name") -> List[str]:
    """
    Extract a list of name strings from a Jikan array of dicts.
    [✓] Data Validation: skips non-dict items and missing keys
    """
    if not items:
        return []
    return [
        item.get(key, "")
        for item in items
        if isinstance(item, dict) and item.get(key)
    ]


def _extract_year(aired: Optional[dict]) -> Optional[int]:
    """
    Safely extract the year from Jikan's 'aired.prop.from' dict.
    [✓] Data Validation: nested .get() chain — never raises AttributeError
    """
    if not aired:
        return None
    try:
        return aired.get("prop", {}).get("from", {}).get("year")
    except AttributeError:
        return None


def _extract_aired_from(aired: Optional[dict]) -> Optional[str]:
    """Extract a human-readable 'from' date string from aired.string."""
    if not aired:
        return None
    return aired.get("string")


def _extract_trailer_url(trailer: Optional[dict]) -> Optional[str]:
    """
    Extract a YouTube trailer URL from the Jikan trailer dict.
    [✓] Data Validation: checks for None and empty values before building URL
    """
    if not trailer:
        return None
    url = trailer.get("url")
    if url and isinstance(url, str) and url.startswith("http"):
        return url
    yt_id = trailer.get("youtube_id")
    if yt_id:
        return f"https://www.youtube.com/watch?v={yt_id}"
    return None


def _extract_broadcast_day(broadcast: Optional[dict]) -> Optional[str]:
    """
    Extract the broadcast day string from Jikan's 'broadcast' dict.
    Jikan v4 returns: {"day": "Saturdays", "time": "23:30", ...}

    [✓] Data Validation: handles None, empty dict, and missing 'day' key
    """
    if not broadcast or not isinstance(broadcast, dict):
        return None
    day = broadcast.get("day")
    return day if day else None


# ─── Public parsers ───────────────────────────────────────────────────────────

def parse_anime(raw: dict) -> Optional[AnimeModel]:
    """
    Parse a single Jikan v4 anime entry dict into an AnimeModel.

    [✓] Extracts all new fields: themes, demographics, season, season_year, broadcast_day
    [✓] Data Validation: every access via .get() — no KeyError possible
    [✓] Robust: wraps model construction in try/except to handle unexpected API changes

    Args:
        raw: Raw dict from the Jikan API ``data`` array.

    Returns:
        AnimeModel instance, or None if the dict is invalid/missing mal_id.
    """
    if not raw or not isinstance(raw, dict):
        logger.warning("parse_anime received invalid data: %s", type(raw))
        return None

    mal_id = raw.get("mal_id")
    if not mal_id:
        logger.warning("parse_anime: missing mal_id, skipping entry.")
        return None

    # ── Image ──────────────────────────────────────────────────────────────────
    images = raw.get("images", {}) or {}
    jpg = images.get("jpg", {}) or {}
    image_url: Optional[str] = (
        jpg.get("large_image_url")
        or jpg.get("image_url")
        or None
    )

    # ── Scores ────────────────────────────────────────────────────────────────
    raw_score = raw.get("score")
    score: Optional[float] = float(raw_score) if raw_score else None

    raw_scored_by = raw.get("scored_by")
    scored_by: Optional[int] = int(raw_scored_by) if raw_scored_by else None

    # ── Aired ─────────────────────────────────────────────────────────────────
    aired_dict = raw.get("aired") or {}
    aired_from     = _extract_aired_from(aired_dict)
    aired_from_year = _extract_year(aired_dict)

    # ── Trailer ───────────────────────────────────────────────────────────────
    trailer_url = _extract_trailer_url(raw.get("trailer"))

    # ── Genres / Themes / Demographics ────────────────────────────────────────
    # [✓] Jikan v4 separates genres, explicit_genres, themes, demographics
    # We merge explicit_genres into genres for display purposes
    genres_raw       = raw.get("genres", []) or []
    explicit_raw     = raw.get("explicit_genres", []) or []
    themes_raw       = raw.get("themes", []) or []
    demographics_raw = raw.get("demographics", []) or []

    # Merge explicit genres into main genres list (keep display unified)
    all_genres_list = _extract_names(genres_raw) + _extract_names(explicit_raw)
    genres_list      = list(dict.fromkeys(all_genres_list))   # deduplicate, preserve order
    themes_list      = _extract_names(themes_raw)
    demographics_list = _extract_names(demographics_raw)

    # ── Season & Broadcast ────────────────────────────────────────────────────
    # [✓] raw["season"] = "spring"/"summer"/"fall"/"winter" (may be None for movies)
    # [✓] raw["year"]   = integer year of the season broadcast
    # [✓] raw["broadcast"]["day"] = "Saturdays" / "Sundays" / None
    season_val: Optional[str] = raw.get("season")
    season_year_val: Optional[int] = raw.get("year")
    broadcast_day_val = _extract_broadcast_day(raw.get("broadcast"))

    try:
        model = AnimeModel(
            mal_id=int(mal_id),
            url=raw.get("url"),
            title=raw.get("title") or "عنوان غير متوفر",
            title_english=raw.get("title_english") or None,
            title_japanese=raw.get("title_japanese") or None,
            media_type=raw.get("type"),
            source=raw.get("source"),
            rating=raw.get("rating"),
            episodes=raw.get("episodes"),
            status=raw.get("status"),
            aired_from=aired_from,
            aired_from_year=aired_from_year,
            # [✓] New fields
            season=season_val,
            season_year=season_year_val,
            broadcast_day=broadcast_day_val,
            duration=raw.get("duration"),
            score=score,
            scored_by=scored_by,
            rank=raw.get("rank"),
            popularity=raw.get("popularity"),
            members=raw.get("members"),
            favorites=raw.get("favorites"),
            genres=genres_list,
            themes=themes_list,
            demographics=demographics_list,
            studios=_extract_names(raw.get("studios", [])),
            image_url=image_url,
            trailer_url=trailer_url,
            synopsis=raw.get("synopsis"),
        )
    except (TypeError, ValueError) as exc:
        logger.error(
            "parse_anime: failed to construct AnimeModel for mal_id=%s: %s", mal_id, exc
        )
        return None

    return model


def parse_anime_list(raw_list: Optional[list]) -> List[AnimeModel]:
    """
    Parse a list of raw Jikan anime dicts into AnimeModel instances.
    Invalid entries are silently skipped (logged at WARNING level).

    [✓] Robust: never raises — bad entries are dropped, not propagated

    Args:
        raw_list: List of raw dicts from the Jikan API.

    Returns:
        List of valid AnimeModel instances (may be empty).
    """
    if not raw_list:
        return []

    models: List[AnimeModel] = []
    for raw in raw_list:
        model = parse_anime(raw)
        if model:
            models.append(model)

    return models
