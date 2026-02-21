"""
CINE BOX – Manga Data Model
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Checklist:
  [✓] source       — مصدر الأصل (Web Manga, Original …) من raw["source"]
  [✓] themes       — موضوعات العمل من raw["themes"]
  [✓] demographics — الجمهور المستهدف من raw["demographics"]
  [✓] جميع الحقول Optional مع Default None
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class MangaModel:
    """
    Typed, immutable representation of a single manga entry from Jikan v4.

    All optional fields default to None so that formatter code can handle
    them gracefully with .get()-style checks.
    """

    # ── Identifiers ───────────────────────────────────────────────────────────
    mal_id: int
    url: Optional[str] = None

    # ── Titles ────────────────────────────────────────────────────────────────
    title: str = "عنوان غير متوفر"
    title_english: Optional[str] = None
    title_japanese: Optional[str] = None

    # ── Classification ────────────────────────────────────────────────────────
    media_type: Optional[str] = None      # Manga / Light Novel / One-shot …
    # [✓] source — مضاف من raw["source"]
    source: Optional[str] = None         # "Manga" / "Web manga" / "Original" …
    status: Optional[str] = None         # "Finished" / "Publishing" …

    # ── Chapters / Volumes ────────────────────────────────────────────────────
    chapters: Optional[int] = None
    volumes: Optional[int] = None

    # ── Publication dates ─────────────────────────────────────────────────────
    published_from: Optional[str] = None
    published_to: Optional[str] = None
    publishing_magazine: Optional[str] = None

    # ── Scores & popularity ───────────────────────────────────────────────────
    score: Optional[float] = None
    scored_by: Optional[int] = None
    rank: Optional[int] = None
    popularity: Optional[int] = None
    members: Optional[int] = None
    favorites: Optional[int] = None

    # ── Genres / Themes / Demographics ────────────────────────────────────────
    # [✓] genres       — الأنواع الرئيسية
    # [✓] themes       — موضوعات من raw["themes"]
    # [✓] demographics — الجمهور المستهدف من raw["demographics"]
    genres: List[str] = field(default_factory=list)
    themes: List[str] = field(default_factory=list)
    demographics: List[str] = field(default_factory=list)

    # ── Authors ───────────────────────────────────────────────────────────────
    authors: List[str] = field(default_factory=list)

    # ── Media ─────────────────────────────────────────────────────────────────
    image_url: Optional[str] = None

    # ── Description ───────────────────────────────────────────────────────────
    synopsis: Optional[str] = None
