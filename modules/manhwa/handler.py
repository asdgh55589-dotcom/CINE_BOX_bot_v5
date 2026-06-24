"""
CINE BOX – Manhwa Handler  (v5.0 — كوري)
================================================================================
يُعالج كل تفاعلات قسم المانهوا الكورية:
  1. دخول القسم (handle_manhwa_section)
  2. البحث النصي (handle_manhwa_search) — بدعم name+year
  3. تفاصيل العمل (handle_manhwa_detail) — مع render_final_template وإصلاح الصور
  4. أفضل 10 (handle_manhwa_top10)

التحسينات في v5.0:
  [✓] render_final_template() — محرك القوالب المركزي الموحد
  [✓] إصلاح عرض الصور: try/except مزدوج
      المحاولة 1: reply_photo مع الصورة + caption
      المحاولة 2: reply_text (fallback نصي عند فشل الصورة)
  [✓] زر "عرض التفاصيل الكاملة" — يوجه لصفحة Instant View على Cloudflare
  [✓] search_limit=15 لنتائج أوسع قبل الفلترة
  [✓] name+year: "Solo Leveling 2018" → بحث + فلترة

الفرق عن قسم المانجا:
  • يستخدم AniList (anilist_id) بدلاً من Jikan (mal_id)
  • التقييم من averageScore (0-100) بدلاً من score (0-10)
  • callback_data: detail_manhwa:<anilist_id>
================================================================================
"""

from telegram import Update
from telegram.ext import ContextTypes

from core.logger import get_logger
from core.utils import clamp_caption
from modules.manhwa.fetcher import fetch_manhwa_by_id, fetch_manhwa_search, fetch_top_manhwa
from modules.manhwa.formatter import format_manhwa_top10, render_final_template
from modules.manhwa.parser import parse_manhwa, parse_manhwa_list
from modules.shared.constants import (
    MSG_API_ERROR,
    MSG_NO_RESULTS,
    MSG_RESULTS_HEADER,
    MSG_SEARCHING,
    MSG_SHORT_QUERY,
    SECTION_PROMPTS,
    build_manhwa_button_label,
    build_result_keyboard,
    build_search_results_keyboard,
    build_section_keyboard,
    build_top10_results_keyboard,
)
from modules.shared.subscription import check_subscription

logger = get_logger(__name__)
_SECTION = "manhwa"


# ─── Section Entry ────────────────────────────────────────────────────────────


async def handle_manhwa_section(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يُفعِّل قسم المانهوا ويعرض رسالة البحث مع زر الرجوع.

    [✓] بوابة الاشتراك أولاً — لا دخول بدون اشتراك
    [✓] يضبط context.user_data["current_section"] = "manhwa"
        حتى يعرف _dispatch_text_search أين يُوجَّه البحث القادم
    [✓] try/except: إذا تعذّر edit_message_text (رسالة قديمة) → reply_text جديد
    """
    query = update.callback_query
    await query.answer()

    if not await check_subscription(update, context):
        return

    context.user_data["current_section"] = _SECTION
    logger.info("User %d entered Manhwa section.", update.effective_user.id)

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


async def handle_manhwa_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعالج البحث النصي في قسم المانهوا.

    تدفق المعالجة:
      1. التحقق من الحد الأدنى للاستعلام (حرفان)
      2. رسالة "جارٍ البحث…" مؤقتة
      3. fetch_manhwa_search() — يستخرج name+year تلقائياً إذا وُجدا
      4. parse_manhwa_list() → List[ManhwaModel]
      5. بناء أزرار النتائج (حتى 10 أزرار) وإرسالها
      6. حذف رسالة التحميل

    [✓] name+year: "Solo Leveling 2018" → search="Solo Leveling" + filter(2018)
    [✓] search_limit=15: نجلب أكثر ثم نُفلتر لضمان 10 نتائج ذات صلة
    [✓] build_manhwa_button_label: يعرض "🟥 Solo Leveling (مانهوا) 90%✨"
    [✓] زر كل نتيجة يحمل callback: detail_manhwa:<anilist_id>

    ملاحظة على AniList:
      • لا scored_by — يُستبدل بـ favourites
      • التقييم averageScore (0-100) يُعرض كنسبة مئوية
    """
    text = update.message.text.strip()

    if len(text) < 2:
        await update.message.reply_text(MSG_SHORT_QUERY, parse_mode="HTML")
        return

    logger.info("User %d searching manhwa: '%s'", update.effective_user.id, text)

    # ── رسالة التحميل المؤقتة ─────────────────────────────────────────────────
    # تُرسَل فوراً لإخبار المستخدم أن البوت يعمل
    status_msg = await update.message.reply_text(
        MSG_SEARCHING.format(query=text), parse_mode="HTML"
    )

    try:
        raw_list = await fetch_manhwa_search(text, limit=15)
    except Exception as exc:
        logger.error("handle_manhwa_search: fetch exception: %s", exc, exc_info=True)
        raw_list = None

    # ── حذف رسالة التحميل (non-fatal) ───────────────────────────────────────
    try:
        await status_msg.delete()
    except Exception:
        pass

    if raw_list is None:
        await update.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return

    models = parse_manhwa_list(raw_list)

    if not models:
        await update.message.reply_text(
            MSG_NO_RESULTS.format(query=text), parse_mode="HTML"
        )
        return

    # ── بناء أزرار النتائج ────────────────────────────────────────────────────
    # كل زر: "🟥 Solo Leveling (مانهوا) 90%✨" → callback detail_manhwa:<id>
    buttons = []
    for model in models[:10]:
        label = build_manhwa_button_label(
            title=model.title_romaji,
            score=model.average_score,  # AniList: averageScore (0-100)
        )
        # anilist_id هو المعرّف في AniList (مغاير من MAL ID)
        cb_data = f"detail_manhwa:{model.anilist_id}"
        buttons.append((label, cb_data))

    keyboard = build_search_results_keyboard(buttons)

    try:
        await update.message.reply_text(
            text=MSG_RESULTS_HEADER,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
    except Exception as exc:
        logger.error("handle_manhwa_search: keyboard send failed: %s", exc)
        await update.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return

    # ── تسجيل في DB (اختياري، non-fatal) ────────────────────────────────────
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


async def handle_manhwa_detail(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعالج callback detail_manhwa:<anilist_id>.

    تدفق المعالجة:
      1. استخراج anilist_id من callback_data
      2. fetch_manhwa_by_id(anilist_id) — جلب التفاصيل من AniList
      3. parse_manhwa(raw) → ManhwaModel
      4. render_final_template(model) → caption HTML موحّد
      5. بناء keyboard (صفحة رسمية + زر Instant View المستقبلي)
      6. إرسال مع الصورة أو بدونها (try/except مزدوج)

    [✓] render_final_template() — نقطة دخول موحدة للقالب
    [✓] إصلاح الصور — المحاولة 1: photo + caption، المحاولة 2: text only
    [✓] زر Instant View يُضاف إذا توفّر MangaUpdates ID (اختياري)

    AniList vs Jikan:
      • المعرّف: anilist_id (ليس mal_id)
      • الصورة: coverImage.extraLarge → large (fallback)
      • لا trailer_url في AniList للمانهوا
    """
    query = update.callback_query
    await query.answer("⏳ جارٍ تحميل التفاصيل…")

    # ── استخراج anilist_id ───────────────────────────────────────────────────
    # شكل callback_data: "detail_manhwa:123456"
    try:
        anilist_id = int(query.data.split(":")[1])
    except (IndexError, ValueError) as exc:
        logger.error("handle_manhwa_detail: invalid callback '%s': %s", query.data, exc)
        await query.answer("⚠️ معرّف غير صالح.", show_alert=True)
        return

    logger.info("User %d → manhwa detail anilist_id=%d", update.effective_user.id, anilist_id)

    # ── جلب التفاصيل من AniList ──────────────────────────────────────────────
    try:
        raw = await fetch_manhwa_by_id(anilist_id)
    except Exception as exc:
        logger.error("fetch_manhwa_by_id exception: %s", exc, exc_info=True)
        raw = None

    if raw is None:
        try:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            pass
        return

    model = parse_manhwa(raw)
    if model is None:
        try:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            pass
        return

    # ── [✓] محرك القوالب الموحد ────────────────────────────────────────────────
    # render_final_template() يُوجَّه إلى format_manhwa_caption()
    # نفس القالب المستخدم في الـ Inline وكل مكان آخر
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

    # ── [✓] إرسال مع الصورة — المحاولة 1 ────────────────────────────────────
    if model.image_url:
        try:
            await query.message.reply_photo(
                photo=model.image_url,
                caption=caption,
                parse_mode="HTML",
                reply_markup=keyboard,
            )
            return  # نجح — ننهي
        except Exception as exc:
            logger.warning(
                "handle_manhwa_detail: reply_photo failed (anilist_id=%d): %s — fallback",
                anilist_id, exc,
            )

    # ── [✓] Fallback النصي — المحاولة 2 ──────────────────────────────────────
    try:
        await query.message.reply_text(
            caption, parse_mode="HTML", reply_markup=keyboard
        )
    except Exception as exc:
        logger.error(
            "handle_manhwa_detail: both sends failed (anilist_id=%d): %s",
            anilist_id, exc,
        )


# ─── Top-10 ───────────────────────────────────────────────────────────────────


async def handle_manhwa_top10(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    يعرض قائمة أفضل 10 مانهوا كورية.

    [✓] fetch_top_manhwa: يجلب الأكثر شهرة (POPULARITY_DESC) من AniList
    [✓] format_manhwa_top10: قائمة منسّقة بالعربية
    [✓] try/except على edit + reply
    """
    query = update.callback_query
    await query.answer("⏳ جارٍ تحميل أفضل 10…")

    logger.info("User %d requested Top-10 manhwa.", update.effective_user.id)

    try:
        raw_list = await fetch_top_manhwa(limit=10)
    except Exception as exc:
        logger.error("fetch_top_manhwa exception: %s", exc, exc_info=True)
        raw_list = None

    if raw_list is None:
        try:
            await query.edit_message_text(MSG_API_ERROR, parse_mode="HTML")
        except Exception:
            await query.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return

    models       = parse_manhwa_list(raw_list)
    message_text = format_manhwa_top10(models)
    keyboard     = build_top10_results_keyboard(_SECTION)

    try:
        await query.edit_message_text(
            text=message_text, parse_mode="HTML", reply_markup=keyboard
        )
    except Exception:
        await query.message.reply_text(
            text=message_text, parse_mode="HTML", reply_markup=keyboard
        )
