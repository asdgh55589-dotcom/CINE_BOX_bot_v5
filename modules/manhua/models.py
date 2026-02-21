"""CINE BOX – Manhua Data Model (AniList, Chinese)."""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class ManhuaModel:
    """Typed representation of a single manhua entry from AniList API."""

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
    external_links: Optional[str] = None

    average_score: Optional[int] = None
    popularity: Optional[int] = None
    favourites: Optional[int] = None
    trending: Optional[int] = None

    genres: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    staff_names: List[str] = field(default_factory=list)

    image_url: Optional[str] = None
    description: Optional[str] = None
    country_of_origin: str = "CN"
