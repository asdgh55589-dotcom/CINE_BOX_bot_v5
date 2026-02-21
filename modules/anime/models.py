"""
CINE BOX – Anime Data Model
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Checklist:
  [✓] themes             — موضوعات العمل من Jikan (raw.themes)
  [✓] demographics       — الديموغرافيا من Jikan (raw.demographics)
  [✓] season             — موسم البث (spring/summer/fall/winter)
  [✓] season_year        — سنة موسم البث
  [✓] broadcast_day      — يوم بث الحلقة الجديدة
  [✓] جميع الحقول Optional مع Fallback None — لمنع KeyError
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class AnimeModel:
    """
    Typed, immutable representation of a single anime entry from Jikan v4.

    All optional fields default to None so formatters can safely call .get()-
    style checks without crashing on missing API data.
    """

    # ── Identifiers ───────────────────────────────────────────────────────────
    mal_id: int
    url: Optional[str] = None

    # ── Titles ────────────────────────────────────────────────────────────────
    title: str = "عنوان غير متوفر"
    title_english: Optional[str] = None
    title_japanese: Optional[str] = None

    # ── Classification ────────────────────────────────────────────────────────
    media_type: Optional[str] = None        # TV / Movie / OVA / ONA / Special …
    source: Optional[str] = None           # Manga / Original / Light Novel …
    rating: Optional[str] = None           # G / PG / PG-13 / R-17+ / R+ / Rx …

    # ── Episodes & airing ─────────────────────────────────────────────────────
    episodes: Optional[int] = None
    status: Optional[str] = None           # "Finished Airing" / "Currently Airing" …
    aired_from: Optional[str] = None       # Human-readable date string
    aired_from_year: Optional[int] = None  # Extracted year integer

    # ── Season / Broadcast ────────────────────────────────────────────────────
    # [✓] season + season_year — للقالب الجديد: "🌸 موسم العرض: شتاء 2024"
    season: Optional[str] = None           # "spring" / "summer" / "fall" / "winter"
    season_year: Optional[int] = None      # Year the seasonal broadcast started
    broadcast_day: Optional[str] = None    # "Saturdays" / "Sundays" … from Jikan broadcast

    # ── Duration ──────────────────────────────────────────────────────────────
    duration: Optional[str] = None

    # ── Scores & popularity ───────────────────────────────────────────────────
    score: Optional[float] = None
    scored_by: Optional[int] = None
    rank: Optional[int] = None
    popularity: Optional[int] = None
    members: Optional[int] = None
    favorites: Optional[int] = None

    # ── Genres / Themes / Demographics ────────────────────────────────────────
    # [✓] genres       — الأنواع الرئيسية (Action, Romance …)
    # [✓] themes       — موضوعات العمل (Isekai, Mecha, Gore …) من raw["themes"]
    # [✓] demographics — الجمهور المستهدف (Shonen, Seinen …) من raw["demographics"]
    genres: List[str] = field(default_factory=list)
    themes: List[str] = field(default_factory=list)
    demographics: List[str] = field(default_factory=list)

    # ── Studios ───────────────────────────────────────────────────────────────
    studios: List[str] = field(default_factory=list)

    # ── Media ─────────────────────────────────────────────────────────────────
    image_url: Optional[str] = None
    trailer_url: Optional[str] = None

    # ── Description ───────────────────────────────────────────────────────────
    synopsis: Optional[str] = None
