"""
CINE BOX – Manhua Handler  (v5.0 — صيني)
================================================================================
يُعالج كل تفاعلات قسم المانها الصينية:
  1. دخول القسم (handle_manhua_section)
  2. البحث النصي (handle_manhua_search) — بدعم name+year
  3. تفاصيل العمل (handle_manhua_detail) — مع render_final_template وإصلاح الصور
  4. أفضل 10 (handle_manhua_top10)

التحسينات في v5.0:
  [✓] render_final_template() — محرك القوالب المركزي الموحد
  [✓] إصلاح عرض الصور: try/except مزدوج
  [✓] name+year: "Martial Peak 2013" → بحث + فلترة
  [✓] search_limit=15

الفرق عن المانهوا:
  • ANILIST_COUNTRY = "CN" (بدلاً من "KR")
  • عنوان اللغة الأصلية: عنوان صيني (title.native)
  • callback_data: detail_manhua:<anilist_id>
================================================================================
"""

from telegram import Update
from telegram.ext import ContextTypes

from core.logger import get_logger
from core.utils import clamp_caption
from modules.manhua.fetcher import fetch_manhua_by_id, fetch_manhua_search, fetch_top_manhua
from modules.manhua.formatter import format_manhua_top10, render_final_template
from modules.manhua.parser import parse_manhua, parse_manhua_list
from modules.shared.constants import (
    MSG_API_ERROR,
    MSG_NO_RESULTS,
    MSG_RESULTS_HEADER,
    MSG_SEARCHING,
    MSG_SHORT_QUERY,
    SECTION_PROMPTS,
    build_manhua_button_label,
    build_result_keyboard,
    build_search_results_keyboard,
    build_section_keyboard,
    build_top10_results_keyboard,
)
from modules.shared.subscription import check_subscription

logger = get_logger(__name__)
_SECTION = "manhua"


# ─── Section Entry ────────────────────────────────────────────────────────────


async def handle_manhua_section(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يُفعِّل قسم المانها ويعرض رسالة البحث.

    [✓] بوابة الاشتراك
    [✓] يضبط current_section = "manhua"
    [✓] try/except للرسائل القديمة
    """
    query = update.callback_query
    await query.answer()

    if not await check_subscription(update, context):
        return

    context.user_data["current_section"] = _SECTION
    logger.info("User %d entered Manhua section.", update.effective_user.id)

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


async def handle_manhua_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعالج البحث النصي في قسم المانها.

    [✓] name+year: "Martial Peak 2013" → search="Martial Peak" + filter(year=2013)
        AniList يُعيد startDate.year → filter_by_year يُوافقه
    [✓] search_limit=15 للتأكد من وجود نتائج كافية بعد الفلترة
    [✓] build_manhua_button_label: "⬛ Martial Peak (مانها) 85%✨"
    [✓] callback: detail_manhua:<anilist_id>
    """
    text = update.message.text.strip()

    if len(text) < 2:
        await update.message.reply_text(MSG_SHORT_QUERY, parse_mode="HTML")
        return

    logger.info("User %d searching manhua: '%s'", update.effective_user.id, text)

    status_msg = await update.message.reply_text(
        MSG_SEARCHING.format(query=text), parse_mode="HTML"
    )

    try:
        raw_list = await fetch_manhua_search(text, limit=15)
    except Exception as exc:
        logger.error("handle_manhua_search: fetch exception: %s", exc, exc_info=True)
        raw_list = None

    try:
        await status_msg.delete()
    except Exception:
        pass

    if raw_list is None:
        await update.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return

    models = parse_manhua_list(raw_list)

    if not models:
        await update.message.reply_text(
            MSG_NO_RESULTS.format(query=text), parse_mode="HTML"
        )
        return

    buttons = []
    for model in models[:10]:
        label = build_manhua_button_label(
            title=model.title_romaji,
            score=model.average_score,  # AniList averageScore (0-100)
        )
        cb_data = f"detail_manhua:{model.anilist_id}"
        buttons.append((label, cb_data))

    keyboard = build_search_results_keyboard(buttons)

    try:
        await update.message.reply_text(
            text=MSG_RESULTS_HEADER,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
    except Exception as exc:
        logger.error("handle_manhua_search: keyboard send failed: %s", exc)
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


async def handle_manhua_detail(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعالج callback detail_manhua:<anilist_id>.

    [✓] render_final_template() — محرك القوالب الموحد
    [✓] إصلاح الصور: try/except مزدوج
        المحاولة 1: reply_photo
        المحاولة 2: reply_text fallback
    """
    query = update.callback_query
    await query.answer("⏳ جارٍ تحميل التفاصيل…")

    try:
        anilist_id = int(query.data.split(":")[1])
    except (IndexError, ValueError) as exc:
        logger.error("handle_manhua_detail: invalid callback '%s': %s", query.data, exc)
        await query.answer("⚠️ معرّف غير صالح.", show_alert=True)
        return

    logger.info("User %d → manhua detail anilist_id=%d", update.effective_user.id, anilist_id)

    try:
        raw = await fetch_manhua_by_id(anilist_id)
    except Exception as exc:
        logger.error("fetch_manhua_by_id exception: %s", exc, exc_info=True)
        raw = None

    if raw is None:
        try:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            pass
        return

    model = parse_manhua(raw)
    if model is None:
        try:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            pass
        return

    # [✓] القالب الموحد
    caption = clamp_caption(render_final_template(model))

    from core.database import db
    is_fav = await db.is_favorite(update.effective_user.id, _SECTION, str(model.anilist_id)) if db else False

    keyboard = build_result_keyboard(
        official_url=model.site_url,
        trailer_url=None,
        section=_SECTION,
        item_id=str(model.anilist_id),
        is_fav=is_fav
    )

    # ── إرسال مع الصورة — المحاولة 1 ─────────────────────────────────────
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
                "handle_manhua_detail: reply_photo failed (anilist_id=%d): %s — fallback",
                anilist_id, exc,
            )

    # ── Fallback النصي — المحاولة 2 ───────────────────────────────────────
    try:
        await query.message.reply_text(
            caption, parse_mode="HTML", reply_markup=keyboard
        )
    except Exception as exc:
        logger.error(
            "handle_manhua_detail: both sends failed (anilist_id=%d): %s",
            anilist_id, exc,
        )


# ─── Top-10 ───────────────────────────────────────────────────────────────────


async def handle_manhua_top10(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعرض قائمة أفضل 10 مانها صينية.

    [✓] fetch_top_manhua: POPULARITY_DESC من AniList (countryOfOrigin=CN)
    [✓] format_manhua_top10: قائمة منسّقة بالعربية
    """
    query = update.callback_query
    await query.answer("⏳ جارٍ تحميل أفضل 10…")

    logger.info("User %d requested Top-10 manhua.", update.effective_user.id)

    try:
        raw_list = await fetch_top_manhua(limit=10)
    except Exception as exc:
        logger.error("fetch_top_manhua exception: %s", exc, exc_info=True)
        raw_list = None

    if raw_list is None:
        try:
            await query.edit_message_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return

    models       = parse_manhua_list(raw_list)
    message_text = format_manhua_top10(models)
    keyboard     = build_top10_results_keyboard(_SECTION)

    try:
        await query.edit_message_text(
            text=message_text, parse_mode="HTML", reply_markup=keyboard
        )
    except Exception:
        await query.message.reply_text(
            text=message_text, parse_mode="HTML", reply_markup=keyboard
        )
