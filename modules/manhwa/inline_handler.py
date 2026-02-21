"""
CINE BOX – Manhwa Inline Handler  (Update #5 — كوري)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Checklist:
  [✓] hashlib MD5 IDs — ID فريد ومستقر
  [✓] تنسيق العنوان: [Name] | [Year] | Manhwa
  [✓] thumbnail_url موجود دائماً (Placeholder عند الحاجة)
  [✓] cache_time=300 في answer()
  [✓] render_final_template() ← الدالة الموحّدة
  [✓] try/except مستقل لكل result
  [✓] 25 نتيجة كحد أقصى
  [✓] AniList: score = averageScore من 100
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
from core.utils import clamp_caption, safe_str
from modules.manhwa.fetcher import fetch_manhwa_search
from modules.manhwa.formatter import render_final_template
from modules.manhwa.models import ManhwaModel
from modules.manhwa.parser import parse_manhwa_list
from modules.shared.mappings import ANILIST_STATUS_MAP

logger = get_logger(__name__)

# [✓] Placeholder — يمنع رفض Telegram للنتائج بدون thumbnail
_PLACEHOLDER_THUMB = "https://i.imgur.com/5PNOIJG.png"


def _make_result_id(section: str, item_id: int | str, title: str) -> str:
    """
    توليد ID فريد ومستقر باستخدام hashlib.MD5.
    [✓] ثابت لنفس العمل → لا flickering في واجهة الـ Inline
    [✓] section prefix يمنع التعارض مع أقسام أخرى
    """
    raw = f"{section}:{item_id}:{title}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def _build_inline_title(model: ManhwaModel) -> str:
    """
    بناء عنوان الـ Inline: [Name] | [Year] | Manhwa 🇰🇷

    مثال: "Solo Leveling | 2018 | Manhwa 🇰🇷"
          "Tower of God | 2010 | Manhwa 🇰🇷"

    [✓] السنة: من start_date
    [✓] "Manhwa" ثابت (AniList لا يوفر نوعاً مختلفاً)
    """
    try:
        name = model.title_romaji or "غير متوفر"

        year_str = "N/A"
        if model.start_date:
            match = re.search(r"\d{4}", str(model.start_date))
            if match:
                year_str = match.group()

        result = f"{name} | {year_str} | Manhwa 🇰🇷"
        if len(result) > 60:
            name_short = name[:38].rstrip() + "…"
            result = f"{name_short} | {year_str} | 🇰🇷"
        return result
    except Exception:
        return model.title_romaji or "غير متوفر"


def _build_inline_description(model: ManhwaModel) -> str:
    """
    الوصف المُختصر: حالة + فصول + تقييم%
    مثال: "✅ مكتمل • 179 فصل • ⭐ 91%"
    """
    try:
        status_raw = safe_str(model.status, "")
        status_ar  = ANILIST_STATUS_MAP.get(status_raw, status_raw) if status_raw else ""

        chapters_str = f"{model.chapters} فصل" if model.chapters else ""
        score_str    = f"{model.average_score}%" if model.average_score else ""

        parts: list[str] = []
        if status_ar:
            parts.append(status_ar)
        if chapters_str:
            parts.append(chapters_str)
        if score_str:
            parts.append(f"⭐ {score_str}")

        return " • ".join(parts)[:100] or "مانهوا كورية"
    except Exception:
        return "🇰🇷 مانهوا كورية"


async def search_manhwa_inline(query: str) -> List:
    """
    تنفيذ البحث عن مانهوا وإرجاع Telegram InlineQueryResult objects.

    تدفق التنفيذ:
    ┌──────────────────────────────────────────────────────────────────────┐
    │ 1. fetch_manhwa_search(query) → raw_list (AniList GraphQL)         │
    │ 2. parse_manhwa_list() → List[ManhwaModel]                        │
    │ 3. لكل model:                                                        │
    │    a. render_final_template(model) → caption الموحّد               │
    │    b. _build_inline_title()        → "Solo Leveling | 2018 | 🇰🇷" │
    │    c. _build_inline_description()  → "✅ مكتمل • 179 فصل • ⭐ 91%"│
    │    d. _make_result_id()            → MD5 hash                      │
    │    e. InlineQueryResultPhoto أو Article + Placeholder              │
    └──────────────────────────────────────────────────────────────────────┘

    [✓] render_final_template() يضمن التناسق الكامل
    [✓] 25 نتيجة كحد أقصى
    """
    try:
        raw_list = await fetch_manhwa_search(query, limit=config.MAX_INLINE_RESULTS)
    except Exception as exc:
        logger.error(
            "search_manhwa_inline: fetcher exception for query='%s': %s",
            query, exc, exc_info=True,
        )
        return []

    if not raw_list:
        return []

    models = parse_manhwa_list(raw_list)
    if not models:
        return []

    results: List = []

    for model in models[: config.MAX_INLINE_RESULTS]:
        try:
            caption      = clamp_caption(render_final_template(model))
            inline_title = _build_inline_title(model)
            description  = _build_inline_description(model)

            # [✓] MD5 — ثابت لنفس العمل
            result_id = _make_result_id("manhwa", model.anilist_id, model.title_romaji)

            reply_markup = None
            if model.site_url:
                try:
                    reply_markup = InlineKeyboardMarkup([[
                        InlineKeyboardButton("🌍 الصفحة الرسمية", url=model.site_url)
                    ]])
                except Exception:
                    pass

            # [✓] Thumbnail — NEVER empty
            thumb_url = model.image_url or _PLACEHOLDER_THUMB

            if model.image_url:
                result = InlineQueryResultPhoto(
                    id=result_id,
                    photo_url=model.image_url,
                    thumbnail_url=thumb_url,
                    title=inline_title,
                    description=description,
                    caption=caption,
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
                    thumbnail_url=_PLACEHOLDER_THUMB,  # [✓] Placeholder مُلزم
                    reply_markup=reply_markup,
                )

            results.append(result)

        except Exception as exc:
            logger.warning(
                "search_manhwa_inline: failed for id=%s: %s",
                getattr(model, "anilist_id", "?"), exc,
            )
            continue

    logger.info(
        "search_manhwa_inline: returning %d/%d results for query='%s'",
        len(results), len(models), query,
    )
    return results
