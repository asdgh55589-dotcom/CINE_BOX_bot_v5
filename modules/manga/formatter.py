"""
CINE BOX – Manga Formatter  (القالب الجديد)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Checklist:
  [✓] القالب الجديد الكامل مع جميع الحقول المطلوبة
  [✓] process_content_metadata() — Rating أولاً + Level 2 تكميلي
  [✓] translate_genres() + translate_themes() من GENRES_MASTER_LIST
  [✓] MANGA_ANIME_DEMOGRAPHICS لترجمة الديموغرافية
  [✓] MANGA_TYPE_MAP, MANGA_STATUS_MAP
  [✓] قاعدة "غير متوفر" — لا حقل فارغ أبداً
  [✓] الكلمة المميزة: "عالم من الحبر والإبداع 🎨"
  [✓] try...except يغلّف بناء الرسالة كاملاً
  [✓] Caption ≤ 1024 chars
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import re
from typing import List, Optional

from config import config
from core.logger import get_logger
from core.utils import clamp_caption, escape_html, format_number, format_score, safe_str, truncate_synopsis
from modules.shared.mappings import (
    MANGA_ANIME_DEMOGRAPHICS,
    MANGA_STATUS_MAP,
    MANGA_TYPE_MAP,
    process_content_metadata,
    translate_genres,
    translate_themes,
)
from modules.manga.models import MangaModel

logger = get_logger(__name__)

# [✓] الكلمة المميزة للمانجا
_MANGA_SIGNATURE = "🎨 عالم من الحبر والإبداع 🎨"


def format_manga_caption(model: MangaModel) -> str:
    """
    Build the full HTML caption for a manga result using the new template.

    Template:
      العنوان | عنوان ياباني | الأنواع | الديموغرافيا | الموضوعات
      عدد الفصول | عدد المجلدات | تاريخ البداية | تاريخ النهاية
      التقييم | عدد التقييمات | المصدر | الحالة
      الكاتب/الرسام | الشعبية | عدد المفضلات | الترتيب
      التصنيف العمري | القصة (4 أسطر)

    [✓] try...except شاملة
    [✓] قاعدة "غير متوفر"
    [✓] الكلمة المميزة في النهاية
    """
    try:
        # ── Titles ────────────────────────────────────────────────────────────
        title    = escape_html(model.title or "غير متوفر")
        title_jp = escape_html(model.title_japanese or "غير متوفر")

        # ── Genres / Demographics / Themes ────────────────────────────────────
        genres_raw = model.genres or []
        themes_raw = model.themes or []
        demo_raw   = model.demographics or []

        genres_display = escape_html(translate_genres(genres_raw)) or "غير متوفر"
        themes_display = escape_html(translate_themes(themes_raw)) or "غير متوفر"

        # [✓] ترجمة الديموغرافيا من MANGA_ANIME_DEMOGRAPHICS
        demo_translated = [
            MANGA_ANIME_DEMOGRAPHICS.get(d, d) for d in demo_raw if d
        ]
        demographics_display = (
            escape_html(", ".join(demo_translated)) if demo_translated else "غير متوفر"
        )

        # ── Chapters / Volumes ────────────────────────────────────────────────
        chapters_display = safe_str(model.chapters, "غير متوفر")
        volumes_display  = safe_str(model.volumes, "غير متوفر")

        # ── Dates ─────────────────────────────────────────────────────────────
        pub_from_display = safe_str(model.published_from, "غير متوفر")
        pub_to_display   = safe_str(model.published_to, "غير متوفر")

        # ── Scores ────────────────────────────────────────────────────────────
        score_display     = format_score(model.score, "/10") if model.score else "غير متوفر"
        scored_by_display = format_number(model.scored_by) if model.scored_by else "غير متوفر"

        # ── Source / Status / Type ────────────────────────────────────────────
        source_display   = MANGA_TYPE_MAP.get(safe_str(model.source, ""), model.source or "غير متوفر")
        status_display   = MANGA_STATUS_MAP.get(safe_str(model.status, ""), model.status or "غير متوفر")
        mag_display      = escape_html(safe_str(model.publishing_magazine, "غير متوفر"))

        # ── Authors ───────────────────────────────────────────────────────────
        authors_display = (
            escape_html(", ".join(model.authors)) if model.authors else "غير متوفر"
        )

        # ── Popularity / Rank / Favorites ─────────────────────────────────────
        popularity_display = f"#{safe_str(model.popularity, 'غير متوفر')}"
        rank_display       = f"#{safe_str(model.rank, 'غير متوفر')}"
        favorites_display  = format_number(model.favorites) if model.favorites else "غير متوفر"

        # ── Rating / Content Warning ───────────────────────────────────────────
        # [✓] process_content_metadata — Rating أولاً (Level 1+2+3)
        # Manga من Jikan لا يوفر MPAA rating — نعتمد على Level 2 (genres/themes)
        rating_raw = None   # Jikan manga has no rating field
        content_warning = process_content_metadata(
            rating=rating_raw,
            genres=genres_raw,
            themes=themes_raw,
            demographics=demo_raw,
        )
        rating_short = "غير متوفر" if not rating_raw else escape_html(rating_raw)

        # ── Synopsis (4 lines) ────────────────────────────────────────────────
        synopsis_text    = truncate_synopsis(model.synopsis, max_chars=350)
        synopsis_display = escape_html(synopsis_text) if synopsis_text else "غير متوفر"

        # ── Build caption ─────────────────────────────────────────────────────
        lines: list[str] = [
            f"• 🎬 <b>العنوان:</b> {title}",
            f"• 🇯🇵 <b>عنوان ياباني:</b> {title_jp}",
            f"• 🎭 <b>النوع:</b> {genres_display}",
            f"• 📊 <b>الديموغرافيا:</b> {demographics_display}",
            f"• 🎲 <b>موضوعات:</b> {themes_display}",
            f"• 🔢 <b>عدد الفصول:</b> {chapters_display}",
            f"• 📦 <b>عدد المجلدات:</b> {volumes_display}",
            f"• 📅 <b>تاريخ البداية:</b> {pub_from_display}",
            f"• 📆 <b>تاريخ النهاية:</b> {pub_to_display}",
            f"• ⭐️ <b>التقييم:</b> {score_display} ✨",
            f"• 🗳 <b>عدد التقييمات:</b> {scored_by_display}",
            f"• 📚 <b>المصدر:</b> {source_display}",
            f"• 🟢 <b>الحالة:</b> {status_display}",
            f"• ✏️ <b>الكاتب/الرسام:</b> {authors_display}",
            f"• 👥 <b>الشعبية:</b> {popularity_display}",
            f"• 💖 <b>عدد المفضلات:</b> {favorites_display}",
            f"• 🏆 <b>الترتيب:</b> {rank_display}",
        ]

        # [✓] التحذيرات
        if content_warning:
            lines.append(f"• 🔞 <b>التصنيف العمري:</b> {rating_short}")
            lines.append(f"\n{content_warning}")
        else:
            lines.append(f"• 🔞 <b>التصنيف العمري:</b> {rating_short}")

        lines.append(f"\n📝 <b>القصة:</b>\n{synopsis_display}")

        # [✓] الكلمة المميزة للمانجا
        lines.append(f"\n{_MANGA_SIGNATURE}")

        caption = "\n".join(lines)

        # Telegram hard-limit
        if len(caption) > config.CAPTION_MAX_CHARS:
            overhead = len(caption) - config.CAPTION_MAX_CHARS + 15
            shorter  = truncate_synopsis(model.synopsis, max_chars=max(50, 350 - overhead))
            synopsis_short = escape_html(shorter) if shorter else "غير متوفر"
            lines[-3] = f"\n📝 <b>القصة:</b>\n{synopsis_short}"
            caption = "\n".join(lines)

        return clamp_caption(caption)

    except Exception as exc:
        logger.error("format_manga_caption: error for mal_id=%s: %s",
                     getattr(model, "mal_id", "?"), exc, exc_info=True)
        title_safe = escape_html(getattr(model, "title", "غير متوفر"))
        score_safe = format_score(getattr(model, "score", None), "/10")
        return (
            f"• 🎬 <b>العنوان:</b> {title_safe}\n"
            f"• ⭐️ <b>التقييم:</b> {score_safe} ✨\n\n"
            f"{_MANGA_SIGNATURE}"
        )


def format_manga_top10(models: List[MangaModel]) -> str:
    """
    Format Top-10 manga as an HTML list.
    [✓] نظام الترجمة الجديد + try...except لكل عنصر
    """
    if not models:
        return "⚠️ لم يتم العثور على بيانات أفضل المانجا حالياً."

    rank_emojis = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    lines: list[str] = ["🏆 <b>أفضل 10 مانجا حاليًا</b>\n━━━━━━━━━━━━━━━━━━"]

    for idx, model in enumerate(models[:10]):
        try:
            emoji   = rank_emojis[idx] if idx < len(rank_emojis) else f"{idx + 1}."
            title   = escape_html(model.title or "غير متوفر")
            score   = format_score(model.score, "/10")
            status  = MANGA_STATUS_MAP.get(safe_str(model.status, ""), model.status or "غير متوفر")
            authors = ", ".join(model.authors[:2]) if model.authors else ""
            author_part = f" — {escape_html(authors)}" if authors else ""
            lines.append(
                f"{emoji} <b>{title}</b>{author_part}\n"
                f"   ⭐ {score} | {status}"
            )
        except Exception as exc:
            logger.warning("format_manga_top10: error for idx=%d: %s", idx, exc)
            continue

    return "\n\n".join(lines)


def format_manga_short(model: MangaModel) -> str:
    """
    Compact inline result description.
    [✓] Inline UI: نوع + حالة + مؤلف + تقييم
    """
    try:
        media_type = MANGA_TYPE_MAP.get(safe_str(model.media_type, ""), model.media_type or "مانجا")
        status     = MANGA_STATUS_MAP.get(safe_str(model.status, ""), model.status or "")
        score      = format_score(model.score, "/10")
        authors    = ", ".join(model.authors[:1]) if model.authors else ""

        parts: list[str] = []
        if media_type:
            parts.append(media_type)
        if status:
            parts.append(status)
        if authors:
            parts.append(f"✏️ {escape_html(authors)}")
        if score and score != "N/A":
            parts.append(f"⭐ {score}")

        return " • ".join(parts)[:100] or "مانجا"
    except Exception:
        return "مانجا"


def format_manga_inline_title(model: MangaModel) -> str:
    """
    Build inline result title: Name [year].
    [✓] الاسم + سنة النشر
    """
    try:
        year = ""
        if model.published_from:
            match = re.search(r"\d{4}", str(model.published_from))
            if match:
                year = match.group()
        title = model.title or "غير متوفر"
        if year:
            return f"{title} [{year}]"
        return title
    except Exception:
        return getattr(model, "title", "غير متوفر") or "غير متوفر"


# ─── Universal Template Engine ────────────────────────────────────────────────
# [✓] render_final_template() — الدالة المركزية الموحّدة لقوالب المانجا
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def render_final_template(model: "MangaModel") -> str:
    """
    الدالة المركزية الموحّدة لتحويل MangaModel → نص HTML جاهز للإرسال.

    نقطة الحقيقة الوحيدة (Single Source of Truth) لكل قوالب المانجا.
    تستدعي format_manga_caption() داخلياً.

    [✓] يُستدعى من: البحث العادي + البحث السريع + قوائم أفضل 10
    [✓] try...except شاملة — لا تُوقف البوت أبداً
    [✓] الكلمة المميزة موجودة دائماً في النهاية

    Args:
        model: MangaModel instance.

    Returns:
        نص HTML كامل، أو رسالة طوارئ بسيطة عند الفشل.
    """
    try:
        return format_manga_caption(model)
    except Exception as exc:
        logger.error(
            "render_final_template [manga]: unexpected error for mal_id=%s: %s",
            getattr(model, "mal_id", "?"),
            exc,
            exc_info=True,
        )
        title_safe = escape_html(getattr(model, "title", "غير متوفر"))
        score_safe = format_score(getattr(model, "score", None), "/10")
        return (
            f"• 🎬 <b>العنوان:</b> {title_safe}\n"
            f"• ⭐️ <b>التقييم:</b> {score_safe} ✨\n\n"
            f"{_MANGA_SIGNATURE}"
        )
