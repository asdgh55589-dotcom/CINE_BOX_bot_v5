"""CINE BOX – Manhwa Parser (AniList JSON → ManhwaModel)."""

from typing import List, Optional

from core.logger import get_logger
from core.utils import format_date
from modules.manhwa.models import ManhwaModel

logger = get_logger(__name__)


def _extract_staff(staff_data: Optional[dict]) -> List[str]:
    """Extract staff full names from AniList staff connection."""
    if not staff_data:
        return []
    nodes = staff_data.get("nodes", [])
    names = []
    for node in nodes:
        if isinstance(node, dict):
            name = node.get("name", {})
            if isinstance(name, dict) and name.get("full"):
                names.append(name["full"])
    return names


def _extract_external_links(links: Optional[list]) -> Optional[str]:
    """Build a comma-separated string of external platform names."""
    if not links:
        return None
    platforms = [
        link.get("site", "") for link in links
        if isinstance(link, dict) and link.get("site")
    ]
    return ", ".join(platforms) if platforms else None


def _extract_tags(tags: Optional[list], limit: int = 5) -> List[str]:
    """Extract non-spoiler tag names, sorted by rank, limited to ``limit``."""
    if not tags:
        return []
    filtered = [
        t for t in tags
        if isinstance(t, dict) and not t.get("isMediaSpoiler", False)
    ]
    filtered.sort(key=lambda t: t.get("rank", 0), reverse=True)
    return [t["name"] for t in filtered[:limit] if t.get("name")]


def parse_manhwa(raw: dict) -> Optional[ManhwaModel]:
    """Parse a single AniList media dict into a ManhwaModel."""
    if not raw or not isinstance(raw, dict):
        return None

    anilist_id = raw.get("id")
    if not anilist_id:
        logger.warning("parse_manhwa: missing id, skipping.")
        return None

    title = raw.get("title", {}) or {}
    cover = raw.get("coverImage", {}) or {}
    image_url: Optional[str] = (
        cover.get("extraLarge") or cover.get("large") or cover.get("medium") or None
    )

    start_date = format_date(raw.get("startDate"))
    end_date = format_date(raw.get("endDate"))
    staff_names = _extract_staff(raw.get("staff"))
    external_links = _extract_external_links(raw.get("externalLinks"))
    tags = _extract_tags(raw.get("tags"))

    try:
        model = ManhwaModel(
            anilist_id=int(anilist_id),
            site_url=raw.get("siteUrl"),
            title_romaji=title.get("romaji") or title.get("english") or "عنوان غير متوفر",
            title_english=title.get("english") or None,
            title_native=title.get("native") or None,
            status=raw.get("status"),
            chapters=raw.get("chapters"),
            volumes=raw.get("volumes"),
            start_date=start_date,
            end_date=end_date,
            external_links=external_links,
            average_score=raw.get("averageScore"),
            popularity=raw.get("popularity"),
            favourites=raw.get("favourites"),
            trending=raw.get("trending"),
            genres=raw.get("genres") or [],
            tags=tags,
            staff_names=staff_names,
            image_url=image_url,
            description=raw.get("description"),
            country_of_origin="KR",
        )
    except (TypeError, ValueError) as exc:
        logger.error("parse_manhwa: failed for id=%s: %s", anilist_id, exc)
        return None

    return model


def parse_manhwa_list(raw_list: Optional[list]) -> List[ManhwaModel]:
    """Parse a list of AniList media dicts into ManhwaModel instances."""
    if not raw_list:
        return []
    models: List[ManhwaModel] = []
    for raw in raw_list:
        model = parse_manhwa(raw)
        if model:
            models.append(model)
    return models
