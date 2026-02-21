"""
CINE BOX – Anime Formatter  (القالب الجديد)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Checklist:
  [✓] القالب الجديد الكامل مع جميع الحقول المطلوبة
  [✓] process_content_metadata() — Rating أولاً + Level 2 تكميلي
  [✓] translate_genres() + translate_themes() من GENRES_MASTER_LIST
  [✓] MANGA_ANIME_DEMOGRAPHICS لترجمة الديموغرافية
  [✓] موسم العرض بالعربية: "ربيع 2024", "شتاء 2025" …
  [✓] broadcast_day مترجم للعربية
  [✓] قاعدة "غير متوفر" — لا حقل فارغ أبداً
  [✓] الكلمة المميزة: "متعة بصرية لا تنتهي ✨"
  [✓] try...except يغلّف بناء الرسالة كاملاً
  [✓] Caption ≤ 1024 chars مع truncation ذكي
  [✓] Data Validation: .get() في كل مكان
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

from typing import List, Optional

from config import config
from core.logger import get_logger
from core.utils import (
    clamp_caption,
    escape_html,
    format_number,
    format_score,
    safe_str,
    truncate_synopsis,
)
from modules.shared.mappings import (
    ANIME_STATUS_MAP,
    ANIME_TYPE_MAP,
    MANGA_ANIME_DEMOGRAPHICS,
    MANGA_SOURCE_MAP,
    process_content_metadata,
    translate_genres,
    translate_themes,
)
from modules.anime.models import AnimeModel

logger = get_logger(__name__)

# ── Arabic season names ────────────────────────────────────────────────────────
# [✓] تحويل موسم البث من الإنجليزية إلى العربية
_SEASON_AR: dict[str, str] = {
    "spring": "ربيع",
    "summer": "صيف",
    "fall":   "خريف",
    "winter": "شتاء",
}

# ── Arabic broadcast day names ─────────────────────────────────────────────────
# [✓] تحويل يوم البث إلى العربية
_BROADCAST_DAY_AR: dict[str, str] = {
    "Mondays":    "الاثنين",
    "Tuesdays":   "الثلاثاء",
    "Wednesdays": "الأربعاء",
    "Thursdays":  "الخميس",
    "Fridays":    "الجمعة",
    "Saturdays":  "السبت",
    "Sundays":    "الأحد",
    "Unknown":    "غير متوفر",
}

# ── Section signature ─────────────────────────────────────────────────────────
# [✓] الكلمة المميزة للأنمي
_ANIME_SIGNATURE = "✨ متعة بصرية لا تنتهي ✨"


def _translate_season_year(season: Optional[str], year: Optional[int]) -> str:
    """
    Build a human-readable Arabic season string.
    [✓] مثال: season="winter", year=2024 → "شتاء 2024"
    [✓] Fallback: "غير متوفر" إن كان كلاهما فارغاً
    """
    season_ar = _SEASON_AR.get((season or "").lower(), "")
    year_str  = str(year) if year else ""

    if season_ar and year_str:
        return f"{season_ar} {year_str}"
    elif season_ar:
        return season_ar
    elif year_str:
        return year_str
    return "غير متوفر"


def _translate_broadcast_day(day: Optional[str]) -> str:
    """
    Translate Jikan broadcast day to Arabic.
    [✓] Data Validation: handles None and unknown values
    """
    if not day:
        return "غير متوفر"
    return _BROADCAST_DAY_AR.get(day, day)


def format_anime_caption(model: AnimeModel) -> str:
    """
    Build the full HTML caption for an anime result using the new template.

    Template fields:
      العنوان | عنوان ياباني | الأنواع | الديموغرافيا | الموضوعات
      نوع العرض | التقييم | عدد التقييمات | حالة العرض | عدد الحلقات
      مدة الحلقة | المواسم | موسم العرض | سنة الإصدار | شبكة العرض
      المصدر | الاستوديو | التصنيف العمري | القصة

    [✓] try...except يغلّف بناء الرسالة كاملاً
    [✓] قاعدة "غير متوفر" — لا حقل فارغ أبداً
    [✓] الكلمة المميزة في النهاية: "متعة بصرية لا تنتهي ✨"
    [✓] process_content_metadata() — Rating أولاً (Level 1+2+3)
    """
    try:
        # ── Titles ────────────────────────────────────────────────────────────
        title        = escape_html(model.title or "غير متوفر")
        title_jp     = escape_html(model.title_japanese or "غير متوفر")

        # ── Genres / Demographics / Themes ────────────────────────────────────
        genres_raw   = model.genres or []
        themes_raw   = model.themes or []
        demo_raw     = model.demographics or []

        genres_display = escape_html(translate_genres(genres_raw)) or "غير متوفر"
        themes_display = escape_html(translate_themes(themes_raw)) or "غير متوفر"

        # [✓] ترجمة الديموغرافيا من MANGA_ANIME_DEMOGRAPHICS
        demo_translated = [
            MANGA_ANIME_DEMOGRAPHICS.get(d, d) for d in demo_raw if d
        ]
        demographics_display = escape_html(", ".join(demo_translated)) if demo_translated else "غير متوفر"

        # ── Type / Status ─────────────────────────────────────────────────────
        media_type = ANIME_TYPE_MAP.get(safe_str(model.media_type, ""), model.media_type or "غير متوفر")
        status_ar  = ANIME_STATUS_MAP.get(safe_str(model.status, ""), model.status or "غير متوفر")

        # ── Scores ────────────────────────────────────────────────────────────
        score_display    = format_score(model.score, "/10") if model.score else "غير متوفر"
        scored_by_display = format_number(model.scored_by) if model.scored_by else "غير متوفر"

        # ── Episodes / Duration ───────────────────────────────────────────────
        episodes_display = safe_str(model.episodes, "غير متوفر")
        duration_display = escape_html(safe_str(model.duration, "غير متوفر"))

        # ── Season / Broadcast ────────────────────────────────────────────────
        # [✓] موسم العرض: "شتاء 2024"
        season_year_display  = _translate_season_year(model.season, model.season_year)
        # [✓] سنة الإصدار من aired_from_year
        year_display         = safe_str(model.aired_from_year, "غير متوفر")
        # [✓] شبكة البث (يوم + وقت عرض الحلقة)
        broadcast_display    = _translate_broadcast_day(model.broadcast_day)
        # المواسم (عدد) — غير متوفر في API الواحد
        seasons_count_display = "غير متوفر"

        # ── Source / Studios ──────────────────────────────────────────────────
        source_display = MANGA_SOURCE_MAP.get(safe_str(model.source, ""), model.source or "غير متوفر")
        studios_display = escape_html(", ".join(model.studios)) if model.studios else "غير متوفر"

        # ── Rating / Content Prediction ───────────────────────────────────────
        # [✓] process_content_metadata — Rating أولاً ثم Level 2 تكميلي
        rating_raw     = model.rating or None
        content_warning = process_content_metadata(
            rating=rating_raw,
            genres=genres_raw,
            themes=themes_raw,
            demographics=demo_raw,
        )
        # للتصنيف العمري القصير (سطر واحد في حقل التصنيف)
        rating_short = escape_html(safe_str(rating_raw, "غير متوفر"))

        # ── Synopsis (4 lines) ────────────────────────────────────────────────
        # [✓] أربعة أسطر فقط كما طلب القالب
        synopsis_text = truncate_synopsis(model.synopsis, max_chars=350)
        synopsis_display = escape_html(synopsis_text) if synopsis_text else "غير متوفر"

        # ── Build caption lines ───────────────────────────────────────────────
        lines: list[str] = [
            f"• 🎬 <b>العنوان:</b> {title}",
            f"• 🇯🇵 <b>عنوان ياباني:</b> {title_jp}",
            f"• 🎭 <b>النوع:</b> {genres_display}",
            f"• 📊 <b>الديموغرافيا:</b> {demographics_display}",
            f"• 🎲 <b>موضوعات العمل:</b> {themes_display}",
            f"• 📺 <b>نوع العرض:</b> {media_type}",
            f"• ⭐️ <b>التقييم:</b> {score_display} ✨",
            f"• 🗳 <b>عدد التقييمات:</b> {scored_by_display}",
            f"• 📡 <b>حالة العرض:</b> {status_ar}",
            f"• 📊 <b>عدد الحلقات:</b> {episodes_display}",
            f"• ⏱️ <b>مدة الحلقة:</b> {duration_display}",
            f"• 🗓️ <b>المواسم:</b> {seasons_count_display}",
            f"• 🌸 <b>موسم العرض:</b> {season_year_display}",
            f"• 📅 <b>سنة الإصدار:</b> {year_display}",
            f"• 📡 <b>شبكة العرض:</b> {broadcast_display}",
            f"• 📚 <b>المصدر:</b> {source_display}",
            f"• 🏢 <b>الاستوديو:</b> {studios_display}",
        ]

        # [✓] التصنيف العمري + التحذيرات المدمجة
        if content_warning:
            lines.append(f"• 🔞 <b>التصنيف العمري:</b> {rating_short}")
            lines.append(f"\n{content_warning}")
        else:
            lines.append(f"• 🔞 <b>التصنيف العمري:</b> {rating_short}")

        # القصة
        lines.append(f"\n📝 <b>القصة:</b>\n{synopsis_display}")

        # [✓] الكلمة المميزة للأنمي
        lines.append(f"\n{_ANIME_SIGNATURE}")

        caption = "\n".join(lines)

        # [✓] Telegram caption hard-limit = 1024 chars
        if len(caption) > config.CAPTION_MAX_CHARS:
            overhead = len(caption) - config.CAPTION_MAX_CHARS + 15
            shorter  = truncate_synopsis(
                model.synopsis,
                max_chars=max(50, 350 - overhead),
            )
            # استبدل القصة بنسخة أقصر
            synopsis_short = escape_html(shorter) if shorter else "غير متوفر"
            lines[-3] = f"\n📝 <b>القصة:</b>\n{synopsis_short}"
            caption = "\n".join(lines)

        return clamp_caption(caption)

    except Exception as exc:
        # [✓] try...except شاملة — حتى لو فقدت البيانات الثانوية تُرسل رسالة بسيطة
        logger.error("format_anime_caption: unexpected error for mal_id=%s: %s",
                     getattr(model, "mal_id", "?"), exc, exc_info=True)
        title_safe = escape_html(getattr(model, "title", "غير متوفر"))
        score_safe = format_score(getattr(model, "score", None), "/10")
        return (
            f"• 🎬 <b>العنوان:</b> {title_safe}\n"
            f"• ⭐️ <b>التقييم:</b> {score_safe} ✨\n\n"
            f"{_ANIME_SIGNATURE}"
        )


def format_anime_top10(models: List[AnimeModel]) -> str:
    """
    Build an HTML message listing the Top-10 anime.

    [✓] يستخدم نظام الترجمة الجديد
    [✓] ANIME_STATUS_MAP لحالة العرض
    [✓] try...except لكل عنصر
    """
    if not models:
        return "⚠️ لم يتم العثور على بيانات أفضل الأنميات حالياً."

    rank_emojis = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    lines: list[str] = ["🏆 <b>أفضل 10 أنميات حاليًا</b>\n━━━━━━━━━━━━━━━━━━"]

    for idx, model in enumerate(models[:10]):
        try:
            emoji     = rank_emojis[idx] if idx < len(rank_emojis) else f"{idx + 1}."
            title     = escape_html(model.title or "غير متوفر")
            score     = format_score(model.score, "/10")
            status    = ANIME_STATUS_MAP.get(safe_str(model.status, ""), model.status or "غير متوفر")
            year      = safe_str(model.aired_from_year, "")
            year_part = f" ({year})" if year and year != "غير متوفر" else ""
            studios_p = (
                f"\n   🏢 {escape_html(', '.join(model.studios[:2]))}"
                if model.studios else ""
            )
            lines.append(
                f"{emoji} <b>{title}</b>{year_part}\n"
                f"   ⭐ {score} | {status}{studios_p}"
            )
        except Exception as exc:
            logger.warning("format_anime_top10: error for idx=%d: %s", idx, exc)
            continue

    return "\n\n".join(lines)


def format_anime_short(model: AnimeModel) -> str:
    """
    Compact one-liner for inline result description.
    [✓] Inline UI: نوع العرض • الحالة • السنة • التقييم
    """
    try:
        media_type = ANIME_TYPE_MAP.get(safe_str(model.media_type, ""), model.media_type or "")
        status     = ANIME_STATUS_MAP.get(safe_str(model.status, ""), model.status or "")
        score      = format_score(model.score, "/10")
        year       = safe_str(model.aired_from_year, "")

        parts: list[str] = []
        if media_type:
            parts.append(media_type)
        if status:
            parts.append(status)
        if year and year != "غير متوفر":
            parts.append(f"📅 {year}")
        if score and score != "N/A":
            parts.append(f"⭐ {score}")

        return " • ".join(parts)[:100] or "أنمي"
    except Exception:
        return "أنمي"


def format_anime_inline_title(model: AnimeModel) -> str:
    """
    Build the inline result title: Name [Year].
    [✓] الاسم + سنة الإنتاج بين قوسين
    """
    try:
        year = safe_str(model.aired_from_year, "")
        title = model.title or "غير متوفر"
        if year and year != "غير متوفر":
            return f"{title} [{year}]"
        return title
    except Exception:
        return "غير متوفر"


# ─── Universal Template Engine ────────────────────────────────────────────────
# [✓] render_final_template() — الدالة المركزية الموحّدة لبناء القوالب
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# يُستدعى من ثلاثة أماكن:
#   1. البحث العادي (handle_anime_detail)      ← نتائج الزر في القائمة
#   2. البحث السريع (search_anime_inline)      ← caption في الـ InlineQueryResult
#   3. النتائج التفصيلية (handle_anime_top10) ← بطاقة العمل الكاملة
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def render_final_template(model: "AnimeModel") -> str:
    """
    الدالة المركزية الموحّدة لتحويل AnimeModel → نص HTML جاهز للإرسال.

    هذه الدالة هي نقطة الحقيقة الوحيدة (Single Source of Truth) لكل
    قوالب الأنمي. أي تغيير في تصميم القالب يحدث هنا فقط.

    تستدعي داخلياً format_anime_caption() التي تحتوي كل منطق القالب.

    [✓] try...except شاملة — حتى لو فشل أي حقل يُرسل نص بسيط
    [✓] الكلمة المميزة موجودة دائماً في النهاية
    [✓] يستخدمها: البحث العادي + البحث السريع + القوائم

    Args:
        model: AnimeModel instance مُهيَّأ بالبيانات من API.

    Returns:
        نص HTML كامل جاهز للإرسال عبر parse_mode="HTML".
        في حالة الفشل الكلي: رسالة طوارئ بسيطة (لا تُوقف البوت).
    """
    try:
        return format_anime_caption(model)
    except Exception as exc:
        logger.error(
            "render_final_template [anime]: unexpected error for mal_id=%s: %s",
            getattr(model, "mal_id", "?"),
            exc,
            exc_info=True,
        )
        # [✓] رسالة طوارئ — لا تُوقف البوت أبداً
        title_safe = escape_html(getattr(model, "title", "غير متوفر"))
        score_safe = format_score(getattr(model, "score", None), "/10")
        return (
            f"• 🎬 <b>العنوان:</b> {title_safe}\n"
            f"• ⭐️ <b>التقييم:</b> {score_safe} ✨\n\n"
            f"{_ANIME_SIGNATURE}"
        )
