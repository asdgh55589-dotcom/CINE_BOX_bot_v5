"""
CINE BOX – Manga Handler  (v5.0)
================================================================================
يُعالج كل تفاعلات قسم المانجا:
  1. دخول القسم (handle_manga_section)
  2. البحث النصي (handle_manga_search) — بدعم name+year
  3. تفاصيل العمل (handle_manga_detail) — مع إصلاح عرض الصور
  4. أفضل 10 (handle_manga_top10)

التحسينات في v5.0:
  [✓] render_final_template() — محرك القوالب الموحد
  [✓] إصلاح عرض الصور: try/except مزدوج (photo → text fallback)
  [✓] search_limit=15 لنتائج أوسع قبل الفلترة
================================================================================
"""

from telegram import Update
from telegram.ext import ContextTypes

from core.logger import get_logger
from core.utils import clamp_caption
from modules.manga.fetcher import fetch_manga_by_id, fetch_manga_search, fetch_top_manga
from modules.manga.formatter import format_manga_top10, render_final_template
from modules.manga.parser import parse_manga, parse_manga_list
from modules.shared.constants import (
    MSG_API_ERROR,
    MSG_NO_RESULTS,
    MSG_RESULTS_HEADER,
    MSG_SEARCHING,
    MSG_SHORT_QUERY,
    SECTION_PROMPTS,
    build_manga_button_label,
    build_result_keyboard,
    build_search_results_keyboard,
    build_section_keyboard,
    build_top10_results_keyboard,
)
from modules.shared.subscription import check_subscription

logger = get_logger(__name__)
_SECTION = "manga"


# ─── Section Entry ────────────────────────────────────────────────────────────


async def handle_manga_section(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يُفعِّل قسم المانجا ويعرض رسالة البحث.

    [✓] بوابة الاشتراك
    [✓] يضبط current_section = "manga"
    [✓] try/except لمعالجة MessageNotModified
    """
    query = update.callback_query
    await query.answer()

    if not await check_subscription(update, context):
        return

    context.user_data["current_section"] = _SECTION
    logger.info("User %d entered Manga section.", update.effective_user.id)

    try:
        await query.edit_message_text(
            text=SECTION_PROMPTS[_SECTION],
            parse_mode="HTML",
            reply_markup=build_section_keyboard(_SECTION),
        )
    except Exception:
        await query.message.reply_text(
            text=SECTION_PROMPTS[_SECTION],
            parse_mode="HTML",
            reply_markup=build_section_keyboard(_SECTION),
        )


# ─── Text Search ──────────────────────────────────────────────────────────────


async def handle_manga_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعالج البحث النصي في قسم المانجا.

    [✓] name+year: "One Piece 2000" → بحث "One Piece" + فلترة 2000 محلياً
    [✓] رسالة تحميل مؤقتة
    [✓] قائمة أزرار تُعرض حتى 10 نتائج
    [✓] تسجيل في DB (اختياري)
    """
    text = update.message.text.strip()

    if len(text) < 2:
        await update.message.reply_text(MSG_SHORT_QUERY, parse_mode="HTML")
        return

    logger.info("User %d searching manga: '%s'", update.effective_user.id, text)

    status_msg = await update.message.reply_text(
        MSG_SEARCHING.format(query=text), parse_mode="HTML"
    )

    try:
        raw_list = await fetch_manga_search(text, limit=15)
    except Exception as exc:
        logger.error("handle_manga_search: fetch exception: %s", exc, exc_info=True)
        raw_list = None

    try:
        await status_msg.delete()
    except Exception:
        pass

    if raw_list is None:
        await update.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return

    models = parse_manga_list(raw_list)

    if not models:
        await update.message.reply_text(
            MSG_NO_RESULTS.format(query=text), parse_mode="HTML"
        )
        return

    buttons = []
    for model in models[:10]:
        label = build_manga_button_label(
            title=model.title,
            media_type=model.media_type,
            score=model.score,
        )
        cb_data = f"detail_manga:{model.mal_id}"
        buttons.append((label, cb_data))

    keyboard = build_search_results_keyboard(buttons)

    try:
        await update.message.reply_text(
            text=MSG_RESULTS_HEADER,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
    except Exception as exc:
        logger.error("handle_manga_search: keyboard send failed: %s", exc)
        await update.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return

    try:
        from core.database import db
        if db is not None:
            await db.log_search(
                user_id=update.effective_user.id,
                section=_SECTION,
                query=text,
                results=len(models),
            )
    except Exception:
        pass


# ─── Detail Callback ──────────────────────────────────────────────────────────


async def handle_manga_detail(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعالج callback detail_manga:<mal_id>.

    [✓] render_final_template() — محرك القوالب الموحد
    [✓] إصلاح عرض الصور — try/except مزدوج:
        المحاولة 1: reply_photo (الصورة + caption)
        المحاولة 2: reply_text (fallback نصي عند فشل الصورة)
    """
    query = update.callback_query
    await query.answer("⏳ جارٍ تحميل التفاصيل…")

    try:
        mal_id = int(query.data.split(":")[1])
    except (IndexError, ValueError) as exc:
        logger.error("handle_manga_detail: invalid callback '%s': %s", query.data, exc)
        await query.answer("⚠️ معرّف غير صالح.", show_alert=True)
        return

    logger.info("User %d → manga detail mal_id=%d", update.effective_user.id, mal_id)

    try:
        raw = await fetch_manga_by_id(mal_id)
    except Exception as exc:
        logger.error("fetch_manga_by_id exception: %s", exc, exc_info=True)
        raw = None

    if raw is None:
        try:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            pass
        return

    model = parse_manga(raw)
    if model is None:
        try:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            pass
        return

    # [✓] محرك القوالب الموحد
    caption  = clamp_caption(render_final_template(model))

    from core.database import db
    is_fav = await db.is_favorite(update.effective_user.id, _SECTION, str(model.mal_id)) if db else False

    keyboard = build_result_keyboard(
        official_url=model.url,
        trailer_url=None,
        section=_SECTION,
        item_id=str(model.mal_id),
        is_fav=is_fav
    )

    # [✓] Try 1: إرسال مع الصورة
    if model.image_url:
        try:
            await query.message.reply_photo(
                photo=model.image_url,
                caption=caption,
                parse_mode="HTML",
                reply_markup=keyboard,
            )
            return
        except Exception as exc:
            logger.warning(
                "handle_manga_detail: reply_photo failed (mal_id=%d): %s — fallback to text",
                mal_id, exc,
            )

    # [✓] Try 2: Fallback النصي
    try:
        await query.message.reply_text(
            caption, parse_mode="HTML", reply_markup=keyboard
        )
    except Exception as exc:
        logger.error("handle_manga_detail: both sends failed (mal_id=%d): %s", mal_id, exc)


# ─── Top-10 ───────────────────────────────────────────────────────────────────


async def handle_manga_top10(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعرض قائمة أفضل 10 مانجا.

    [✓] fetch_top_manga: يجلب من Jikan /top/manga (أعلى تقييماً)
    [✓] format_manga_top10: ينسّق القائمة بالعربية
    """
    query = update.callback_query
    await query.answer("⏳ جارٍ تحميل أفضل 10…")

    logger.info("User %d requested Top-10 manga.", update.effective_user.id)

    try:
        raw_list = await fetch_top_manga(limit=10)
    except Exception as exc:
        logger.error("fetch_top_manga exception: %s", exc, exc_info=True)
        raw_list = None

    if raw_list is None:
        try:
            await query.edit_message_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return

    models       = parse_manga_list(raw_list)
    message_text = format_manga_top10(models)
    keyboard     = build_top10_results_keyboard(_SECTION)

    try:
        await query.edit_message_text(
            text=message_text, parse_mode="HTML", reply_markup=keyboard
        )
    except Exception:
        await query.message.reply_text(
            text=message_text, parse_mode="HTML", reply_markup=keyboard
        )
