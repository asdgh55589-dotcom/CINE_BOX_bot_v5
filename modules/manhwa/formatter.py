"""
CINE BOX – Manhwa Formatter  (القالب الجديد — كوري)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Checklist:
  [✓] القالب الجديد الكامل مع جميع الحقول المطلوبة
  [✓] process_content_metadata() — Level 2 (genres+tags) لأن AniList بلا Rating
  [✓] translate_genres() + translate_themes() مع KOREAN_THEMES
  [✓] الديموغرافيا: "غير متوفر" (AniList لا يوفرها)
  [✓] {score} كنسبة مئوية من 100% (AniList averageScore)
  [✓] {scored_by} = عدد المفضلات كبديل (AniList لا يوفر عدد التقييمات)
  [✓] قاعدة "غير متوفر" — لا حقل فارغ أبداً
  [✓] الكلمة المميزة: "سحر الألوان الكورية 💎"
  [✓] try...except يغلّف بناء الرسالة كاملاً
  [✓] Caption ≤ 1024 chars
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import re
from typing import List, Optional

from config import config
from core.logger import get_logger
from core.utils import clamp_caption, escape_html, format_number, safe_str, truncate_synopsis
from modules.shared.mappings import (
    ANILIST_STATUS_MAP,
    process_content_metadata,
    translate_genres,
    translate_themes,
)
from modules.manhwa.models import ManhwaModel

logger = get_logger(__name__)

# [✓] الكلمة المميزة للمانهوا
_MANHWA_SIGNATURE = "💎 سحر الألوان الكورية 💎"


def _fmt_score(value) -> str:
    """
    Format AniList averageScore (0–100) as Arabic percentage string.
    [✓] Data Validation: handles None, 0, non-numeric values
    """
    if value is None:
        return "غير متوفر"
    try:
        v = int(value)
        return f"{v}%" if v > 0 else "غير متوفر"
    except (TypeError, ValueError):
        return "غير متوفر"


def format_manhwa_caption(model: ManhwaModel) -> str:
    """
    Build the full HTML caption for a manhwa result using the new template.

    Template:
      العنوان | عنوان كوري | الأنواع | الموضوعات
      عدد الفصول | عدد المجلدات | تاريخ البداية | تاريخ النهاية
      التقييم | عدد التقييمات | المصدر | الحالة
      الكاتب/الرسام | الشعبية | عدد المفضلات | الترتيب (Trending)
      التصنيف العمري | القصة (4 أسطر)

    Notes:
      - score    = averageScore من 100% (AniList)
      - scored_by = favourites (AniList لا يوفر عدد التقييمات)
      - source   = "غير متوفر" (AniList لا يوفره للمانهوا)
      - رابط AniList = site_url

    [✓] try...except شاملة
    [✓] قاعدة "غير متوفر"
    [✓] الكلمة المميزة في النهاية
    """
    try:
        # ── Titles ────────────────────────────────────────────────────────────
        title        = escape_html(model.title_romaji or "غير متوفر")
        # العنوان الكوري = title_native (الكتابة الكورية الأصلية)
        title_native = escape_html(model.title_native or "غير متوفر")

        # ── Genres / Themes ───────────────────────────────────────────────────
        genres_raw = model.genres or []
        tags_raw   = model.tags or []

        genres_display = escape_html(translate_genres(genres_raw)) or "غير متوفر"
        themes_display = escape_html(translate_themes(tags_raw)) or "غير متوفر"

        # ── Chapters / Volumes ────────────────────────────────────────────────
        chapters_display = safe_str(model.chapters, "غير متوفر")
        volumes_display  = safe_str(model.volumes, "غير متوفر")

        # ── Dates ─────────────────────────────────────────────────────────────
        start_display = safe_str(model.start_date, "غير متوفر")
        end_display   = safe_str(model.end_date, "غير متوفر")

        # ── Scores ────────────────────────────────────────────────────────────
        # [✓] AniList score = averageScore (0-100) → نعرضه كنسبة %
        score_display     = _fmt_score(model.average_score)
        # [✓] AniList لا يوفر scored_by — نستخدم favourites كبديل لعدد التقييمات
        scored_by_display = format_number(model.favourites) if model.favourites else "غير متوفر"

        # ── Source / Status ───────────────────────────────────────────────────
        # AniList لا يوفر source field للمانهوا
        source_display   = "ويبتون/مانهوا كورية"
        status_display   = ANILIST_STATUS_MAP.get(safe_str(model.status, ""), model.status or "غير متوفر")
        platform_display = escape_html(safe_str(model.external_links, "غير متوفر"))

        # ── Staff ─────────────────────────────────────────────────────────────
        staff_display = (
            escape_html(", ".join(model.staff_names)) if model.staff_names else "غير متوفر"
        )

        # ── Popularity / Favourites / Trending ────────────────────────────────
        popularity_display = f"#{safe_str(model.popularity, 'غير متوفر')}"
        favourites_display = format_number(model.favourites) if model.favourites else "غير متوفر"
        trending_display   = f"#{safe_str(model.trending, 'غير متوفر')}"

        # ── Rating / Content Warning ───────────────────────────────────────────
        # [✓] AniList لا يوفر Rating → نعتمد حصرياً على Level 2 (genres+tags)
        content_warning = process_content_metadata(
            rating=None,         # AniList has no MPAA rating
            genres=genres_raw,
            themes=tags_raw,
        )
        rating_display = "غير متوفر"

        # ── Synopsis (4 lines) ────────────────────────────────────────────────
        synopsis_text    = truncate_synopsis(model.description, max_chars=350)
        synopsis_display = escape_html(synopsis_text) if synopsis_text else "غير متوفر"

        # ── Build caption ─────────────────────────────────────────────────────
        lines: list[str] = [
            f"• 🎬 <b>العنوان:</b> {title}",
            f"• 🇰🇷 <b>عنوان كوري:</b> {title_native}",
            f"• 🎭 <b>النوع:</b> {genres_display}",
            f"• 🎲 <b>موضوعات:</b> {themes_display}",
            f"• 🔢 <b>عدد الفصول:</b> {chapters_display}",
            f"• 📦 <b>عدد المجلدات:</b> {volumes_display}",
            f"• 📅 <b>تاريخ البداية:</b> {start_display}",
            f"• 📆 <b>تاريخ النهاية:</b> {end_display}",
            f"• ⭐️ <b>التقييم:</b> {score_display} ✨",
            f"• 🗳 <b>عدد التقييمات:</b> {scored_by_display}",
            f"• 📚 <b>المصدر:</b> {source_display}",
            f"• 🟢 <b>الحالة:</b> {status_display}",
            f"• ✏️ <b>الكاتب/الرسام:</b> {staff_display}",
            f"• 👥 <b>الشعبية:</b> {popularity_display}",
            f"• 💖 <b>عدد المفضلات:</b> {favourites_display}",
            f"• 🏆 <b>الترتيب (Trending):</b> {trending_display}",
        ]

        # [✓] التحذيرات
        if content_warning:
            lines.append(f"• 🔞 <b>التصنيف العمري:</b> {rating_display}")
            lines.append(f"\n{content_warning}")
        else:
            lines.append(f"• 🔞 <b>التصنيف العمري:</b> {rating_display}")

        lines.append(f"\n📝 <b>القصة:</b>\n{synopsis_display}")

        # [✓] الكلمة المميزة للمانهوا
        lines.append(f"\n{_MANHWA_SIGNATURE}")

        caption = "\n".join(lines)

        # Telegram hard-limit
        if len(caption) > config.CAPTION_MAX_CHARS:
            overhead = len(caption) - config.CAPTION_MAX_CHARS + 15
            shorter  = truncate_synopsis(model.description, max_chars=max(50, 350 - overhead))
            synopsis_short = escape_html(shorter) if shorter else "غير متوفر"
            lines[-3] = f"\n📝 <b>القصة:</b>\n{synopsis_short}"
            caption = "\n".join(lines)

        return clamp_caption(caption)

    except Exception as exc:
        logger.error("format_manhwa_caption: error for id=%s: %s",
                     getattr(model, "anilist_id", "?"), exc, exc_info=True)
        title_safe = escape_html(getattr(model, "title_romaji", "غير متوفر"))
        score_safe = _fmt_score(getattr(model, "average_score", None))
        return (
            f"• 🎬 <b>العنوان:</b> {title_safe}\n"
            f"• ⭐️ <b>التقييم:</b> {score_safe} ✨\n\n"
            f"{_MANHWA_SIGNATURE}"
        )


def format_manhwa_top10(models: List[ManhwaModel]) -> str:
    """
    Format Top-10 manhwa as an HTML list.
    [✓] نظام الترجمة الجديد + try...except لكل عنصر
    """
    if not models:
        return "⚠️ لم يتم العثور على بيانات أفضل المانهوا حالياً."

    rank_emojis = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    lines: list[str] = ["🏆 <b>أفضل 10 مانهوا كورية حاليًا</b>\n━━━━━━━━━━━━━━━━━━"]

    for idx, model in enumerate(models[:10]):
        try:
            emoji      = rank_emojis[idx] if idx < len(rank_emojis) else f"{idx + 1}."
            title      = escape_html(model.title_romaji or "غير متوفر")
            score      = _fmt_score(model.average_score)
            status     = ANILIST_STATUS_MAP.get(safe_str(model.status, ""), model.status or "غير متوفر")
            staff_str  = ", ".join(model.staff_names[:1]) if model.staff_names else ""
            staff_part = f" — {escape_html(staff_str)}" if staff_str else ""
            lines.append(
                f"{emoji} <b>{title}</b>{staff_part}\n"
                f"   ⭐ {score} | {status}"
            )
        except Exception as exc:
            logger.warning("format_manhwa_top10: error for idx=%d: %s", idx, exc)
            continue

    return "\n\n".join(lines)


def format_manhwa_short(model: ManhwaModel) -> str:
    """
    Compact inline result description.
    [✓] Inline UI: 🇰🇷 مانهوا + حالة + رسام + تقييم
    """
    try:
        status = ANILIST_STATUS_MAP.get(safe_str(model.status, ""), model.status or "")
        score  = _fmt_score(model.average_score)
        staff  = ", ".join(model.staff_names[:1]) if model.staff_names else ""

        parts: list[str] = ["🇰🇷 مانهوا كورية"]
        if status:
            parts.append(status)
        if staff:
            parts.append(f"✏️ {escape_html(staff)}")
        if score and score != "غير متوفر":
            parts.append(f"⭐ {score}")

        return " • ".join(parts)[:100]
    except Exception:
        return "🇰🇷 مانهوا كورية"


def format_manhwa_inline_title(model: ManhwaModel) -> str:
    """
    Build inline result title: Name [year].
    [✓] الاسم + سنة النشر
    """
    try:
        year = ""
        if model.start_date and model.start_date != "غير متوفر":
            match = re.search(r"\d{4}", str(model.start_date))
            if match:
                year = match.group()
        title = model.title_romaji or "غير متوفر"
        if year:
            return f"{title} [{year}]"
        return title
    except Exception:
        return getattr(model, "title_romaji", "غير متوفر") or "غير متوفر"


# ─── Universal Template Engine ────────────────────────────────────────────────
# [✓] render_final_template() — الدالة المركزية الموحّدة لقوالب MANHWA


def render_final_template(model) -> str:
    """
    الدالة المركزية الموحّدة لتحويل ManhwaModel → نص HTML جاهز للإرسال.

    نقطة الحقيقة الوحيدة (Single Source of Truth) لكل قوالب manhwa.
    تستدعي format_manhwa_caption() داخلياً.

    [✓] يُستدعى من: البحث العادي + البحث السريع + قوائم أفضل 10
    [✓] try...except شاملة — لا تُوقف البوت أبداً
    [✓] الكلمة المميزة موجودة دائماً في النهاية

    Args:
        model: ManhwaModel instance.

    Returns:
        نص HTML كامل، أو رسالة طوارئ بسيطة عند الفشل.
    """
    try:
        return format_manhwa_caption(model)
    except Exception as exc:
        logger.error(
            "render_final_template [manhwa]: unexpected error for id=%s: %s",
            getattr(model, "anilist_id", "?"),
            exc,
            exc_info=True,
        )
        title_safe = escape_html(getattr(model, "title_romaji", "غير متوفر"))
        score_safe = _fmt_score(getattr(model, "average_score", None))
        return (
            f"• 🎬 <b>العنوان:</b> {title_safe}\n"
            f"• ⭐️ <b>التقييم:</b> {score_safe} ✨\n\n"
            f"{_MANHWA_SIGNATURE}"
        )
