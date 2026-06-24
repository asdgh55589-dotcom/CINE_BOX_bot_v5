"""
CINE BOX – Anime Handler  (v5.0)
================================================================================
يُعالج كل تفاعلات قسم الأنمي:
  1. دخول القسم (handle_anime_section)
  2. البحث النصي (handle_anime_search) — بدعم name+year
  3. تفاصيل العمل (handle_anime_detail) — مع إصلاح عرض الصور
  4. أفضل 10 (handle_anime_top10)

التحسينات في v5.0:
  [✓] render_final_template() — محرك القوالب المركزي الموحد
      يُستدعى في: البحث العادي + detail callback + Inline
  [✓] إصلاح عرض الصور: try/except مزدوج
      - المحاولة الأولى: reply_photo مع الصورة
      - المحاولة الثانية: reply_text مع الـ caption (إذا فشلت الصورة)
  [✓] search_limit رُفع إلى 15 لتغطية نتائج أفضل
================================================================================
"""

from telegram import Update
from telegram.ext import ContextTypes

from core.logger import get_logger
from core.utils import clamp_caption
from modules.anime.fetcher import fetch_anime_by_id, fetch_anime_search, fetch_top_anime
from modules.anime.formatter import format_anime_caption, format_anime_top10, render_final_template
from modules.anime.parser import parse_anime, parse_anime_list
from modules.shared.constants import (
    MSG_API_ERROR,
    MSG_NO_RESULTS,
    MSG_RESULTS_HEADER,
    MSG_SEARCHING,
    MSG_SHORT_QUERY,
    SECTION_PROMPTS,
    build_anime_button_label,
    build_result_keyboard,
    build_search_results_keyboard,
    build_section_keyboard,
    build_top10_results_keyboard,
)
from modules.shared.subscription import check_subscription

logger = get_logger(__name__)
_SECTION = "anime"


# ─── Section Entry ────────────────────────────────────────────────────────────


async def handle_anime_section(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يُفعِّل قسم الأنمي ويعرض رسالة البحث مع الأزرار.

    [✓] بوابة الاشتراك أولاً
    [✓] يضبط context.user_data["current_section"] = "anime"
    [✓] try/except لمعالجة حالة انتهاء صلاحية الرسالة (MessageNotModified)
    """
    query = update.callback_query
    await query.answer()

    if not await check_subscription(update, context):
        return

    context.user_data["current_section"] = _SECTION
    logger.info("User %d entered Anime section.", update.effective_user.id)

    try:
        await query.edit_message_text(
            text=SECTION_PROMPTS[_SECTION],
            parse_mode="HTML",
            reply_markup=build_section_keyboard(_SECTION),
        )
    except Exception:
        # إذا تعذّر التعديل (رسالة قديمة أو Inline keyboard مختلف)
        # نُرسل رسالة جديدة
        await query.message.reply_text(
            text=SECTION_PROMPTS[_SECTION],
            parse_mode="HTML",
            reply_markup=build_section_keyboard(_SECTION),
        )


# ─── Text Search ──────────────────────────────────────────────────────────────


async def handle_anime_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعالج البحث النصي في قسم الأنمي.

    تدفق المعالجة:
      1. التحقق من الحد الأدنى لطول الاستعلام (2 أحرف)
      2. عرض رسالة "جارٍ البحث…" مؤقتة
      3. استدعاء fetch_anime_search (يدعم name+year تلقائياً)
      4. حذف رسالة "جارٍ البحث…"
      5. بناء قائمة أزرار النتائج وإرسالها

    [✓] name+year: المستخدم يكتب "Naruto 2010" → يُجلب "Naruto" ويُفلتر بـ 2010
    [✓] search_limit = 15 للحصول على نتائج أوسع قبل الفلترة
    [✓] قائمة أزرار تتيح للمستخدم اختيار العمل المناسب
    """
    text = update.message.text.strip()

    if len(text) < 2:
        await update.message.reply_text(MSG_SHORT_QUERY, parse_mode="HTML")
        return

    logger.info("User %d searching anime: '%s'", update.effective_user.id, text)

    # ── رسالة التحميل المؤقتة ─────────────────────────────────────────────────
    status_msg = await update.message.reply_text(
        MSG_SEARCHING.format(query=text), parse_mode="HTML"
    )

    try:
        # search_limit=15: نجلب أكثر لنحصل على نتائج أفضل بعد الفلترة
        raw_list = await fetch_anime_search(text, limit=15)
    except Exception as exc:
        logger.error(
            "handle_anime_search: fetch raised exception: %s", exc, exc_info=True
        )
        raw_list = None

    # ── حذف رسالة التحميل ────────────────────────────────────────────────────
    try:
        await status_msg.delete()
    except Exception:
        pass  # لا بأس إذا تعذّر الحذف

    if raw_list is None:
        await update.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return

    models = parse_anime_list(raw_list)

    if not models:
        await update.message.reply_text(
            MSG_NO_RESULTS.format(query=text), parse_mode="HTML"
        )
        return

    # ── بناء أزرار النتائج ────────────────────────────────────────────────────
    # كل زر يعرض: [نوع] [الاسم] [تقييم] ويحمل detail_anime:<mal_id>
    buttons = []
    for model in models[:10]:  # نعرض حتى 10 نتائج كأزرار
        label = build_anime_button_label(
            title=model.title,
            media_type=model.media_type,
            score=model.score,
        )
        cb_data = f"detail_anime:{model.mal_id}"
        buttons.append((label, cb_data))

    keyboard = build_search_results_keyboard(buttons)

    try:
        await update.message.reply_text(
            text=MSG_RESULTS_HEADER,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
    except Exception as exc:
        logger.error("handle_anime_search: failed to send results keyboard: %s", exc)
        await update.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return

    # ── تسجيل في DB (اختياري) ────────────────────────────────────────────────
    try:
        from core.database import db
        if db is not None:
            await db.log_search(
                user_id=update.effective_user.id,
                section=_SECTION,
                query=text,
                results=len(models),
            )
    except Exception as exc:
        logger.debug("DB log_search skipped: %s", exc)


# ─── Detail Callback ──────────────────────────────────────────────────────────


async def handle_anime_detail(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعالج callback detail_anime:<mal_id> لعرض تفاصيل أنمي كامل.

    [✓] render_final_template() — محرك القوالب المركزي الموحد
        يُنتج نفس القالب المستخدم في Inline والبحث العادي
    [✓] إصلاح عرض الصور — try/except مزدوج:
        المحاولة 1: reply_photo مع الصورة والـ caption
        المحاولة 2: reply_text بالـ caption فقط (fallback عند فشل الصورة)
    [✓] Telegram message length guard: caption ≤ 1024 chars
    """
    query = update.callback_query
    await query.answer("⏳ جارٍ تحميل التفاصيل…")

    # ── استخراج MAL ID من callback_data ──────────────────────────────────────
    # شكل callback_data: "detail_anime:123456"
    try:
        mal_id = int(query.data.split(":")[1])
    except (IndexError, ValueError) as exc:
        logger.error("handle_anime_detail: invalid callback data '%s': %s", query.data, exc)
        await query.answer("⚠️ معرّف غير صالح.", show_alert=True)
        return

    logger.info("User %d → anime detail mal_id=%d", update.effective_user.id, mal_id)

    # ── جلب البيانات الكاملة ──────────────────────────────────────────────────
    try:
        raw = await fetch_anime_by_id(mal_id)
    except Exception as exc:
        logger.error("fetch_anime_by_id exception: %s", exc, exc_info=True)
        raw = None

    if raw is None:
        try:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            pass
        return

    model = parse_anime(raw)
    if model is None:
        try:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            pass
        return

    # ── [✓] محرك القوالب الموحد ────────────────────────────────────────────────
    # render_final_template() يُنتج نفس الناتج في كل أماكن الاستخدام
    caption  = clamp_caption(render_final_template(model))

    from core.database import db
    is_fav = await db.is_favorite(update.effective_user.id, _SECTION, str(model.mal_id)) if db else False

    keyboard = build_result_keyboard(
        official_url=model.url,
        trailer_url=model.trailer_url,
        section=_SECTION,
        item_id=str(model.mal_id),
        is_fav=is_fav
    )

    # ── [✓] إرسال مع الصورة — Try 1 ──────────────────────────────────────────
    if model.image_url:
        try:
            await query.message.reply_photo(
                photo=model.image_url,
                caption=caption,
                parse_mode="HTML",
                reply_markup=keyboard,
            )
            return  # نجح الإرسال مع الصورة — ننهي هنا
        except Exception as exc:
            logger.warning(
                "handle_anime_detail: reply_photo failed for mal_id=%d: %s — falling back to text",
                mal_id, exc,
            )
            # لا نُوقف — نكمل إلى Fallback النصي

    # ── [✓] Fallback النصي — Try 2 ───────────────────────────────────────────
    # يُستخدم إذا: لا صورة، أو فشل رفع الصورة (رابط منتهي، حجم كبير، إلخ)
    try:
        await query.message.reply_text(
            caption,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
    except Exception as exc:
        logger.error("handle_anime_detail: both photo and text send failed for mal_id=%d: %s", mal_id, exc)


# ─── Top-10 ───────────────────────────────────────────────────────────────────


async def handle_anime_top10(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعرض قائمة أفضل 10 أنميات حالياً.

    [✓] fetch_top_anime: يجلب أعلى الأنميات تقييماً من Jikan /top/anime
    [✓] format_anime_top10: ينسّق القائمة بالعربية مع ترتيب العنوان + التقييم
    [✓] try/except لكل من edit_message_text و reply_text
    """
    query = update.callback_query
    await query.answer("⏳ جارٍ تحميل أفضل 10…")

    logger.info("User %d requested Top-10 anime.", update.effective_user.id)

    try:
        raw_list = await fetch_top_anime(limit=10)
    except Exception as exc:
        logger.error("fetch_top_anime exception: %s", exc, exc_info=True)
        raw_list = None

    if raw_list is None:
        try:
            await query.edit_message_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return

    models       = parse_anime_list(raw_list)
    message_text = format_anime_top10(models)
    keyboard     = build_top10_results_keyboard(_SECTION)

    try:
        await query.edit_message_text(
            text=message_text, parse_mode="HTML", reply_markup=keyboard
        )
    except Exception:
        # إذا تعذّر التعديل (رسالة محذوفة أو غير مؤهلة) — نُرسل جديدة
        await query.message.reply_text(
            text=message_text, parse_mode="HTML", reply_markup=keyboard
        )
