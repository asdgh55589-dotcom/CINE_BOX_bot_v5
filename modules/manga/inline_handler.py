"""
CINE BOX – Manga Inline Handler  (Update #5)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Checklist:
  [✓] hashlib MD5 IDs — ID فريد ومستقر
  [✓] تنسيق العنوان: [Name] | [Year] | [Type]
  [✓] thumbnail_url موجود دائماً (Placeholder عند الحاجة)
  [✓] cache_time=300 في answer()
  [✓] render_final_template() ← الدالة الموحّدة
  [✓] try/except مستقل لكل result
  [✓] 25 نتيجة كحد أقصى
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import hashlib
import re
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
from core.utils import clamp_caption, safe_str, format_score
from modules.manga.fetcher import fetch_manga_search
from modules.manga.formatter import render_final_template
from modules.manga.models import MangaModel
from modules.manga.parser import parse_manga_list
from modules.shared.mappings import MANGA_STATUS_MAP, MANGA_TYPE_MAP

logger = get_logger(__name__)

# [✓] Placeholder — Telegram يرفض InlineQueryResult بدون thumbnail صامتاً
_PLACEHOLDER_THUMB = "https://i.imgur.com/5PNOIJG.png"


def _make_result_id(section: str, item_id: int | str, title: str) -> str:
    """
    توليد ID فريد ومستقر باستخدام hashlib.MD5.
    [✓] ثابت لنفس العمل → Telegram يُخزّن النتيجة في الـ Cache
    [✓] يمنع التكرار بين أقسام مختلفة (section prefix)
    """
    raw = f"{section}:{item_id}:{title}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def _build_inline_title(model: MangaModel) -> str:
    """
    بناء عنوان الـ Inline بالتنسيق: [Name] | [Year] | [Type]

    مثال: "One Piece | 1997 | Manga"
          "Tokyo Ghoul | 2011 | Manga"

    [✓] السنة: مستخرجة من published_from بـ regex
    [✓] النوع: مترجم من MANGA_TYPE_MAP
    [✓] قاعدة "غير متوفر": N/A عند غياب البيانات
    """
    try:
        name = model.title or "غير متوفر"

        # استخراج السنة من published_from مثل "1/1997" أو "2/3/2011"
        year_str = "N/A"
        if model.published_from:
            match = re.search(r"\d{4}", str(model.published_from))
            if match:
                year_str = match.group()

        # نوع المانجا من MANGA_TYPE_MAP
        type_raw = safe_str(model.media_type, "")
        type_str = MANGA_TYPE_MAP.get(type_raw, type_raw) if type_raw else "Manga"

        result = f"{name} | {year_str} | {type_str}"
        if len(result) > 60:
            name_short = name[:40].rstrip() + "…"
            result = f"{name_short} | {year_str} | {type_str}"
        return result
    except Exception:
        return model.title or "غير متوفر"


def _build_inline_description(model: MangaModel) -> str:
    """
    الوصف المُختصر للـ Inline: حالة + عدد الفصول + تقييم
    مثال: "✅ مكتمل • 1085 فصل • ⭐ 9.0/10"
    [✓] ≤ 100 حرف
    """
    try:
        status_raw = safe_str(model.status, "")
        status_ar  = MANGA_STATUS_MAP.get(status_raw, status_raw) if status_raw else ""

        chapters_str = f"{model.chapters} فصل" if model.chapters else ""
        score_str    = format_score(model.score, "/10") if model.score else ""

        parts: list[str] = []
        if status_ar:
            parts.append(status_ar)
        if chapters_str:
            parts.append(chapters_str)
        if score_str and score_str != "N/A":
            parts.append(f"⭐ {score_str}")

        return " • ".join(parts)[:100] or "مانجا"
    except Exception:
        return "مانجا"


async def search_manga_inline(query: str) -> List:
    """
    تنفيذ البحث عن مانجا وإرجاع Telegram InlineQueryResult objects.

    تدفق التنفيذ:
    ┌──────────────────────────────────────────────────────────────────────┐
    │ 1. fetch_manga_search(query) → raw_list                            │
    │ 2. parse_manga_list() → List[MangaModel]                          │
    │ 3. لكل model:                                                        │
    │    a. render_final_template(model) → caption الموحّد               │
    │    b. _build_inline_title()        → "One Piece | 1997 | Manga"    │
    │    c. _build_inline_description()  → "✅ مستمر • 1085 فصل • ⭐ 9.0"│
    │    d. _make_result_id()            → MD5 hash                      │
    │    e. InlineQueryResultPhoto أو Article + Placeholder              │
    └──────────────────────────────────────────────────────────────────────┘

    [✓] render_final_template() يضمن التناسق الكامل
    [✓] MD5 IDs ثابتة للـ Cache
    [✓] Placeholder لضمان الظهور
    [✓] 25 نتيجة كحد أقصى
    """
    try:
        raw_list = await fetch_manga_search(query, limit=config.MAX_INLINE_RESULTS)
    except Exception as exc:
        logger.error(
            "search_manga_inline: fetcher exception for query='%s': %s",
            query, exc, exc_info=True,
        )
        return []

    if not raw_list:
        return []

    models = parse_manga_list(raw_list)
    if not models:
        return []

    results: List = []

    for model in models[: config.MAX_INLINE_RESULTS]:
        try:
            # [✓] القالب الموحّد — نفس render_final_template المستخدم في البحث العادي
            caption = clamp_caption(render_final_template(model))

            # [✓] "One Piece | 1997 | Manga"
            inline_title = _build_inline_title(model)

            # [✓] "✅ مكتمل • 1085 فصل • ⭐ 9.0/10"
            description = _build_inline_description(model)

            # [✓] MD5 ثابت — يمنع مشكلة الـ IDs المكررة
            result_id = _make_result_id("manga", model.mal_id, model.title)

            # زر الصفحة الرسمية (اختياري)
            reply_markup = None
            if model.url:
                try:
                    reply_markup = InlineKeyboardMarkup([[
                        InlineKeyboardButton("🌍 الصفحة الرسمية", url=model.url)
                    ]])
                except Exception:
                    pass

            # [✓] Thumbnail — NEVER empty
            thumb_url = model.image_url or _PLACEHOLDER_THUMB

            if model.image_url:
                result = InlineQueryResultPhoto(
                    id=result_id,
                    photo_url=model.image_url,
                    thumbnail_url=thumb_url,         # [✓] دائماً موجود
                    title=inline_title,              # [✓] "One Piece | 1997 | Manga"
                    description=description,         # [✓] وصف مختصر
                    caption=caption,                 # [✓] القالب الكامل
                    parse_mode="HTML",
                    reply_markup=reply_markup,
                )
            else:
                result = InlineQueryResultArticle(
                    id=result_id,
                    title=inline_title,
                    description=description,
                    input_message_content=InputTextMessageContent(
                        message_text=caption,
                        parse_mode="HTML",
                    ),
                    thumbnail_url=_PLACEHOLDER_THUMB,  # [✓] Placeholder
                    reply_markup=reply_markup,
                )

            results.append(result)

        except Exception as exc:
            logger.warning(
                "search_manga_inline: failed for mal_id=%s: %s",
                getattr(model, "mal_id", "?"), exc,
            )
            continue

    logger.info(
        "search_manga_inline: returning %d/%d results for query='%s'",
        len(results), len(models), query,
    )
    return results
