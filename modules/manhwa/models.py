"""CINE BOX – Manhwa Data Model (AniList)."""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class ManhwaModel:
    """Typed representation of a single manhwa entry from AniList API."""

    anilist_id: int
    site_url: Optional[str] = None

    title_romaji: str = "عنوان غير متوفر"
    title_english: Optional[str] = None
    title_native: Optional[str] = None

    status: Optional[str] = None
    chapters: Optional[int] = None
    volumes: Optional[int] = None

    start_date: Optional[str] = None
    end_date: Optional[str] = None
    external_links: Optional[str] = None    # e.g. "Webtoon, Naver"

    average_score: Optional[int] = None     # out of 100
    popularity: Optional[int] = None
    favourites: Optional[int] = None
    trending: Optional[int] = None

    genres: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    staff_names: List[str] = field(default_factory=list)

    image_url: Optional[str] = None
    description: Optional[str] = None
    country_of_origin: str = "KR"
