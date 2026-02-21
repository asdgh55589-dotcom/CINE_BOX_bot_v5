"""
CINE BOX – Anime Inline Handler  (Update #5)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Checklist:
  [✓] hashlib MD5 IDs — ID فريد ومستقر لكل نتيجة (يمنع الـ Conflict)
  [✓] تنسيق العنوان: [Name] | [Year] | [Type]  ← المطلوب في Update #5
  [✓] thumbnail_url موجود دائماً (Placeholder عند غياب الصورة)
  [✓] cache_time=300 ثانية في answer()
  [✓] الرسالة المرسلة = render_final_template() (الدالة الموحّدة)
  [✓] InlineQueryResultPhoto إذا وُجدت صورة (الأفضل للعرض)
  [✓] InlineQueryResultArticle + Placeholder إذا لا صورة (Fallback)
  [✓] try/except مستقل لكل result — فشل واحد لا يوقف الباقي
  [✓] 25 نتيجة كحد أقصى (MAX_INLINE_RESULTS)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import hashlib
from typing import List

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQueryResultArticle,
    InlineQueryResultPhoto,
    InputTextMessageContent,
)

from config import config
from core.logger import get_logger
from core.utils import clamp_caption, safe_str
from modules.anime.fetcher import fetch_anime_search
from modules.anime.formatter import render_final_template
from modules.anime.models import AnimeModel
from modules.anime.parser import parse_anime_list
from modules.shared.mappings import ANIME_TYPE_MAP

logger = get_logger(__name__)

# ── Placeholder image ─────────────────────────────────────────────────────────
# [✓] يُستخدم حين لا تتوفر صورة للعمل
# Telegram يرفض InlineQueryResult بدون thumbnail_url صامتاً (السبب الرئيسي لعدم الظهور)
_PLACEHOLDER_THUMB = "https://i.imgur.com/5PNOIJG.png"


def _make_result_id(section: str, item_id: int | str, title: str) -> str:
    """
    توليد ID فريد ومستقر باستخدام hashlib.MD5.

    لماذا MD5 هنا وليس UUID؟
    ────────────────────────────────────────────────────────────────
    • UUID.uuid4() يُولّد ID عشوائي في كل مرة → يُبطل Cache Telegram
    • MD5(section:id:title) ثابت لنفس العمل → Telegram يُخزّن النتيجة
    • هذا يحل مشكلة اختفاء النتائج عند إعادة البحث
    ────────────────────────────────────────────────────────────────

    [✓] لا تكرار: section + item_id + title تُعطي تركيبة فريدة
    [✓] طول ثابت: 32 حرف hex (Telegram يقبل حتى 64 حرف)
    [✓] Deterministic: نفس المدخلات → نفس الـ ID دائماً

    Args:
        section:  اسم القسم ("anime", "manga", …) لمنع التعارض بين الأقسام
        item_id:  معرّف العمل من API (MAL ID أو AniList ID)
        title:    عنوان العمل للتأكيد على الفرادة

    Returns:
        String MD5 hex digest (32 chars).
    """
    raw = f"{section}:{item_id}:{title}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def _build_inline_title(model: AnimeModel) -> str:
    """
    بناء عنوان النتيجة بالتنسيق المطلوب: [Name] | [Year] | [Type]

    ────────────────────────────────────────────────────────────────
    المطلوب في Update #5:
      تنسيق الإنلاين: [الاسم] | [السنة] | [النوع]
      مثال: "Naruto | 2002 | TV"
            "Death Note | 2006 | TV"
            "Spirited Away | 2001 | Movie"
    ────────────────────────────────────────────────────────────────

    [✓] قاعدة "غير متوفر": لا حقل فارغ → يُستبدل بـ N/A
    [✓] Data Validation: .get() على كل وصول
    [✓] الطول المقصور: ≤ 64 حرف (حد Telegram)

    Args:
        model: AnimeModel instance مُهيَّأ.

    Returns:
        String بالتنسيق "[Name] | [Year] | [Type]"
    """
    try:
        name = model.title or "غير متوفر"

        # السنة: من season_year أو aired_from_year
        year_val = model.season_year or model.aired_from_year
        year_str = str(year_val) if year_val else "N/A"

        # النوع: مترجم من ANIME_TYPE_MAP
        type_raw = safe_str(model.media_type, "")
        type_str = ANIME_TYPE_MAP.get(type_raw, type_raw) if type_raw else "N/A"

        result = f"{name} | {year_str} | {type_str}"

        # [✓] تقصير إلى 60 حرف مع "…" لتجنب اقتطاع Telegram
        if len(result) > 60:
            name_short = name[:40].rstrip() + "…"
            result = f"{name_short} | {year_str} | {type_str}"

        return result
    except Exception:
        return model.title or "غير متوفر"


def _build_inline_description(model: AnimeModel) -> str:
    """
    بناء وصف النتيجة للعرض تحت العنوان في الـ Inline.

    يعرض: حالة العرض + عدد الحلقات + التقييم
    مثال: "✅ منتهي • 220 حلقة • ⭐ 7.9/10"

    [✓] مُختصر لـ ≤ 100 حرف (Telegram يقتطع الطويل)
    [✓] قاعدة "غير متوفر" — لا حقل فارغ أبداً
    """
    from modules.shared.mappings import ANIME_STATUS_MAP
    from core.utils import format_score

    try:
        status_raw = safe_str(model.status, "")
        status_ar  = ANIME_STATUS_MAP.get(status_raw, status_raw) if status_raw else ""

        eps_str   = f"{model.episodes} حلقة" if model.episodes else ""
        score_str = format_score(model.score, "/10") if model.score else ""

        parts: list[str] = []
        if status_ar:
            parts.append(status_ar)
        if eps_str:
            parts.append(eps_str)
        if score_str and score_str != "N/A":
            parts.append(f"⭐ {score_str}")

        return " • ".join(parts)[:100] or "أنمي"
    except Exception:
        return "أنمي"


async def search_anime_inline(query: str) -> List:
    """
    تنفيذ البحث عن أنمي وإرجاع قائمة Telegram InlineQueryResult objects.

    تدفق التنفيذ:
    ┌──────────────────────────────────────────────────────────────────────┐
    │ 1. fetch_anime_search(query) → raw_list (مع smart_filter_results)  │
    │ 2. parse_anime_list(raw_list) → List[AnimeModel]                   │
    │ 3. لكل model:                                                        │
    │    a. render_final_template(model) → caption كامل                  │
    │    b. _build_inline_title(model)  → "Naruto | 2002 | TV"           │
    │    c. _build_inline_description() → "✅ منتهي • 220 حلقة • ⭐ 7.9" │
    │    d. _make_result_id()           → MD5 hash ثابت ومستقر           │
    │    e. إذا image_url موجود → InlineQueryResultPhoto                 │
    │       وإلا              → InlineQueryResultArticle + Placeholder    │
    └──────────────────────────────────────────────────────────────────────┘

    [✓] render_final_template() ← يضمن التناسق مع البحث العادي
    [✓] MD5 IDs ← يحل مشكلة اختفاء النتائج
    [✓] Placeholder ← يضمن ظهور النتائج دائماً
    [✓] try/except لكل result ← فشل واحد لا يوقف الباقي
    [✓] 25 نتيجة كحد أقصى

    Args:
        query: نص البحث بعد استخراج الـ prefix (AN).

    Returns:
        List of InlineQueryResult* objects (up to MAX_INLINE_RESULTS).
    """
    # ── 1. جلب النتائج الخام ─────────────────────────────────────────────
    try:
        raw_list = await fetch_anime_search(query, limit=config.MAX_INLINE_RESULTS)
    except Exception as exc:
        logger.error(
            "search_anime_inline: fetcher exception for query='%s': %s",
            query, exc, exc_info=True,
        )
        return []

    if not raw_list:
        logger.info("search_anime_inline: no results for query='%s'", query)
        return []

    # ── 2. تحويل إلى Models ───────────────────────────────────────────────
    models = parse_anime_list(raw_list)
    if not models:
        return []

    results: List = []

    # ── 3. بناء InlineQueryResult لكل نتيجة ─────────────────────────────
    for model in models[: config.MAX_INLINE_RESULTS]:
        try:
            # [✓] render_final_template — نفس القالب المستخدم في البحث العادي
            caption = clamp_caption(render_final_template(model))

            # [✓] العنوان بالتنسيق الجديد: "Naruto | 2002 | TV"
            inline_title = _build_inline_title(model)

            # [✓] الوصف: "✅ منتهي • 220 حلقة • ⭐ 7.9/10"
            description = _build_inline_description(model)

            # [✓] MD5 hash ثابت — يحل مشكلة تكرار الـ IDs
            result_id = _make_result_id("anime", model.mal_id, model.title)

            # [✓] زر الصفحة الرسمية (اختياري — لا يُوقف البوت إذا فشل)
            reply_markup = None
            if model.url:
                try:
                    reply_markup = InlineKeyboardMarkup([[
                        InlineKeyboardButton("🌍 الصفحة الرسمية", url=model.url)
                    ]])
                except Exception:
                    pass  # non-fatal: reply_markup يبقى None

            # [✓] Thumbnail — NEVER empty (السبب الأساسي لعدم ظهور النتائج)
            # Telegram يرفض InlineQueryResult بدون thumbnail_url صامتاً
            thumb_url = model.image_url or _PLACEHOLDER_THUMB

            if model.image_url:
                # ── الحالة الأمثل: InlineQueryResultPhoto ─────────────────
                # يُظهر صورة كاملة + caption عند الضغط
                # أفضل تجربة مستخدم في الـ Inline
                result = InlineQueryResultPhoto(
                    id=result_id,
                    photo_url=model.image_url,     # الصورة الكاملة
                    thumbnail_url=thumb_url,        # [✓] مصغّرة في القائمة
                    title=inline_title,             # [✓] "Naruto | 2002 | TV"
                    description=description,        # [✓] "✅ منتهي • 220 حلقة"
                    caption=caption,                # [✓] القالب الكامل
                    parse_mode="HTML",
                    reply_markup=reply_markup,
                )
            else:
                # ── Fallback: InlineQueryResultArticle ─────────────────────
                # يُستخدم حين لا تتوفر صورة العمل
                # [✓] thumbnail_url = Placeholder — لا يُترك فارغاً أبداً
                result = InlineQueryResultArticle(
                    id=result_id,
                    title=inline_title,
                    description=description,
                    input_message_content=InputTextMessageContent(
                        message_text=caption,
                        parse_mode="HTML",
                    ),
                    thumbnail_url=_PLACEHOLDER_THUMB,  # [✓] مطلق الوجود
                    reply_markup=reply_markup,
                )

            results.append(result)

        except Exception as exc:
            # [✓] خطأ في بناء نتيجة واحدة لا يوقف بقية النتائج
            logger.warning(
                "search_anime_inline: failed to build result for mal_id=%s: %s",
                getattr(model, "mal_id", "?"),
                exc,
            )
            continue

    logger.info(
        "search_anime_inline: returning %d/%d results for query='%s'",
        len(results), len(models), query,
    )
    return results
