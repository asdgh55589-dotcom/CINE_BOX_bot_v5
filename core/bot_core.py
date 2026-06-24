"""
CINE BOX – Bot Core Module
================================================================================
يبني Application instance كامل مع:
  • ApplicationBuilder مع ضبط connect_timeout و read_timeout على 60 ثانية.
  • تسجيل جميع Handlers بترتيب الأولوية الصحيح.
  • /information command جديد.
  • Lifecycle hooks للاتصال بـ DB وإغلاقه.

ترتيب تسجيل Handlers (مهم — python-telegram-bot يُطابق بالترتيب):
  1. CommandHandler   — الأوامر (/start, /help, /about, /faq, /information)
  2. CallbackQueryHandler (subscription) — بوابة الاشتراك الإلزامي
  3. CallbackQueryHandler (section entries) — دخول الأقسام
  4. CallbackQueryHandler (top-10) — قوائم أفضل 10
  5. CallbackQueryHandler (navigation) — التنقل والقوائم
  6. CallbackQueryHandler (detail) — تفاصيل العمل
  7. InlineQueryHandler  — وضع البحث السريع
  8. MessageHandler      — البحث النصي العادي
  9. error_handler       — معالجة الأخطاء
================================================================================
"""

from telegram import Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    InlineQueryHandler,
    MessageHandler,
    filters,
)

from config import config
from core.database import db
from core.logger import get_logger

logger = get_logger(__name__)


def build_application() -> Application:
    """
    بناء وإرجاع Application مُهيَّأ بالكامل.

    إعدادات ApplicationBuilder:
      • connect_timeout=60: مهلة إنشاء الاتصال مع Telegram API.
                            يمنع توقف البوت إذا استغرق الاتصال وقتاً طويلاً.
      • read_timeout=60:    مهلة انتظار رد Telegram API.
                            رُفعت من القيمة الافتراضية (5s) لمنع أخطاء timeout
                            على الاتصالات البطيئة أو المستضافة في مناطق بعيدة.
      • write_timeout=60:   مهلة إرسال البيانات (مهم لرفع الصور والملفات الكبيرة).
      • pool_timeout=60:    مهلة الحصول على connection من connection pool.

    Returns:
        Application instance مُهيَّأ وجاهز للـ Polling.
    """
    application: Application = (
        ApplicationBuilder()
        .token(config.BOT_TOKEN)
        # ── [✓] رفع جميع مهل الاتصال إلى 60 ثانية ──────────────────────────
        # connect_timeout: مهلة إنشاء TCP connection مع خوادم Telegram
        .connect_timeout(60)
        # read_timeout: مهلة انتظار الرد بعد إرسال الطلب
        .read_timeout(60)
        # write_timeout: مهلة انتظار اكتمال إرسال البيانات
        .write_timeout(60)
        # pool_timeout: مهلة الحصول على connection جاهز من الـ pool
        .pool_timeout(60)
        .build()
    )

    # ── استيراد مؤجل لتجنب Circular Imports عند تحميل الوحدة ────────────────
    # يُستورد كل handler من وحدته الخاصة عند الحاجة فقط.

    from modules.anime.handler import (
        handle_anime_detail,
        handle_anime_section,
        handle_anime_search,
        handle_anime_top10,
    )
    from modules.manga.handler import (
        handle_manga_detail,
        handle_manga_section,
        handle_manga_search,
        handle_manga_top10,
    )
    from modules.manhwa.handler import (
        handle_manhwa_detail,
        handle_manhwa_section,
        handle_manhwa_search,
        handle_manhwa_top10,
    )
    from modules.manhua.handler import (
        handle_manhua_detail,
        handle_manhua_section,
        handle_manhua_search,
        handle_manhua_top10,
    )
    from modules.cinema.handler import (
        handle_cinema_detail,
        handle_cinema_section,
        handle_cinema_search,
        handle_cinema_top10,
    )
    from modules.shared.constants import (
        CB_ANIME,
        CB_BACK_MAIN,
        CB_MANGA,
        CB_MANHUA,
        CB_MANHWA,
        CB_CINEMA,
        CB_TOP10_ANIME,
        CB_TOP10_MANGA,
        CB_TOP10_MANHUA,
        CB_TOP10_MANHWA,
        CB_TOP10_CINEMA,
        CB_TOP10_MENU,
        CB_MY_FAVORITES,
        CB_TOGGLE_FAV,
        CB_INFORMATION,
        handle_about_command,
        handle_back_to_main,
        handle_faq_command,
        handle_help_command,
        handle_information_command,
        handle_start_command,
        handle_top10_menu,
        handle_my_favorites,
        handle_toggle_favorite_callback,
    )
    from modules.shared.inline_handler import handle_inline_query
    from modules.shared.subscription import (
        CB_CHECK_SUBSCRIPTION,
        handle_check_subscription_callback,
    )

    # ── 1. Command Handlers ───────────────────────────────────────────────────
    # يُسجَّل كل أمر نصي يبدأ بـ "/" كـ CommandHandler مستقل.
    application.add_handler(CommandHandler("start",       handle_start_command))
    application.add_handler(CommandHandler("help",        handle_help_command))
    application.add_handler(CommandHandler("about",       handle_about_command))
    application.add_handler(CommandHandler("faq",         handle_faq_command))
    # [✓] أمر جديد: /information — يعرض البيانات التقنية للبوت
    application.add_handler(CommandHandler("information", handle_information_command))

    # ── 2. Subscription Check Callback ───────────────────────────────────────
    # يُسجَّل أولاً حتى يُطابَق قبل أي CallbackQuery آخر.
    application.add_handler(
        CallbackQueryHandler(
            handle_check_subscription_callback,
            pattern=f"^{CB_CHECK_SUBSCRIPTION}$",
        )
    )

    # ── 3. Section Entry Callbacks ────────────────────────────────────────────
    # كل زر قسم يُرسل callback_data ثابت معرَّف في constants.py.
    application.add_handler(CallbackQueryHandler(handle_anime_section,  pattern=f"^{CB_ANIME}$"))
    application.add_handler(CallbackQueryHandler(handle_manga_section,  pattern=f"^{CB_MANGA}$"))
    application.add_handler(CallbackQueryHandler(handle_manhwa_section, pattern=f"^{CB_MANHWA}$"))
    application.add_handler(CallbackQueryHandler(handle_manhua_section, pattern=f"^{CB_MANHUA}$"))
    application.add_handler(CallbackQueryHandler(handle_cinema_section, pattern=f"^{CB_CINEMA}$"))

    # ── 4. Top-10 Callbacks ───────────────────────────────────────────────────
    application.add_handler(CallbackQueryHandler(handle_anime_top10,  pattern=f"^{CB_TOP10_ANIME}$"))
    application.add_handler(CallbackQueryHandler(handle_manga_top10,  pattern=f"^{CB_TOP10_MANGA}$"))
    application.add_handler(CallbackQueryHandler(handle_manhwa_top10, pattern=f"^{CB_TOP10_MANHWA}$"))
    application.add_handler(CallbackQueryHandler(handle_manhua_top10, pattern=f"^{CB_TOP10_MANHUA}$"))
    application.add_handler(CallbackQueryHandler(handle_cinema_top10, pattern=f"^{CB_TOP10_CINEMA}$"))

    # ── 5. Navigation Callbacks ───────────────────────────────────────────────
    application.add_handler(CallbackQueryHandler(handle_top10_menu,   pattern=f"^{CB_TOP10_MENU}$"))
    application.add_handler(CallbackQueryHandler(handle_my_favorites, pattern=f"^{CB_MY_FAVORITES}$"))
    application.add_handler(CallbackQueryHandler(handle_toggle_favorite_callback, pattern=f"^{CB_TOGGLE_FAV}:"))
    application.add_handler(CallbackQueryHandler(handle_back_to_main, pattern=f"^{CB_BACK_MAIN}$"))

    # ── 6. Detail Callbacks ───────────────────────────────────────────────────
    # نمط regex: "detail_anime:" + أي رقم (MAL ID أو AniList ID)
    application.add_handler(
        CallbackQueryHandler(handle_anime_detail,  pattern=r"^detail_anime:\d+$")
    )
    application.add_handler(
        CallbackQueryHandler(handle_manga_detail,  pattern=r"^detail_manga:\d+$")
    )
    application.add_handler(
        CallbackQueryHandler(handle_manhwa_detail, pattern=r"^detail_manhwa:\d+$")
    )
    application.add_handler(
        CallbackQueryHandler(handle_manhua_detail, pattern=r"^detail_manhua:\d+$")
    )
    application.add_handler(
        CallbackQueryHandler(handle_cinema_detail, pattern=r"^detail_cinema:(movie|tv):\d+$")
    )

    # ── 7. Inline Query Handler ───────────────────────────────────────────────
    # يُعالج كل استعلامات البحث السريع (@CINE_BOXBOT AN naruto …)
    application.add_handler(InlineQueryHandler(handle_inline_query))

    # ── 8. Text Message Handler ───────────────────────────────────────────────
    # يستقبل كل رسالة نصية عادية (غير أمر) ويُوجهها للقسم النشط.
    # filters.TEXT & ~filters.COMMAND: نصي وليس أمراً مثل /start
    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            _dispatch_text_search,
        )
    )

    # ── 9. Error Handler ──────────────────────────────────────────────────────
    # يستقبل كل استثناء لم تُعالجه Handlers الأخرى.
    application.add_error_handler(_error_handler)

    # ── Lifecycle Hooks ───────────────────────────────────────────────────────
    # post_init:     يُستدعى بعد تهيئة Application (قبل الـ Polling).
    # post_shutdown: يُستدعى عند الإيقاف الصحيح.
    application.post_init     = _on_startup
    application.post_shutdown = _on_shutdown

    logger.info(
        "Application built successfully. "
        "Handlers registered: commands=5, callbacks=%d, inline=1, message=1, error=1",
        # callback handlers count: subscription(1) + sections(4) + top10(4) + nav(2) + details(4) = 15
        15,
    )
    return application


# ─── Text Search Dispatcher ───────────────────────────────────────────────────


async def _dispatch_text_search(update: Update, context) -> None:
    """
    توجيه الرسائل النصية العادية للدالة المناسبة بناءً على القسم النشط.

    يقرأ context.user_data["current_section"] الذي يضبطه handle_*_section
    عند دخول القسم. إذا لم يُحدَّد قسم، يُرشَد المستخدم للقائمة الرئيسية.

    بوابة الاشتراك: يُطبَّق فحص check_subscription قبل أي معالجة.
    """
    from modules.shared.subscription import check_subscription

    # ── بوابة الاشتراك ────────────────────────────────────────────────────────
    if not await check_subscription(update, context):
        # إذا لم يشترك المستخدم، تُرسَل رسالة الاشتراك وتتوقف المعالجة
        return

    # ── قراءة القسم النشط من user_data ────────────────────────────────────────
    section = context.user_data.get("current_section")

    if section == "anime":
        from modules.anime.handler import handle_anime_search
        await handle_anime_search(update, context)

    elif section == "manga":
        from modules.manga.handler import handle_manga_search
        await handle_manga_search(update, context)

    elif section == "manhwa":
        from modules.manhwa.handler import handle_manhwa_search
        await handle_manhwa_search(update, context)

    elif section == "manhua":
        from modules.manhua.handler import handle_manhua_search
        await handle_manhua_search(update, context)

    elif section == "cinema":
        from modules.cinema.handler import handle_cinema_search
        await handle_cinema_search(update, context)

    else:
        # لم يُختر قسم بعد — إرشاد المستخدم
        await update.message.reply_text(
            "👋 يرجى اختيار قسم أولاً من القائمة الرئيسية.\n"
            "استخدم /start للعودة إلى القائمة.",
            parse_mode="HTML",
        )


# ─── Error Handler ────────────────────────────────────────────────────────────


async def _error_handler(update: object, context) -> None:
    """
    معالجة مركزية لكل الاستثناءات غير المعالجة.

    يسجّل الخطأ كاملاً مع traceback في الـ log.
    يُحاول إرسال رسالة تنبيه للمستخدم إذا كان Update متاحاً.
    لا يُوقف حلقة الأحداث أبداً.
    """
    logger.error(
        "Unhandled exception while processing update: %s",
        context.error,
        exc_info=context.error,
    )

    if not isinstance(update, Update):
        # الخطأ حدث خارج سياق Update (مثل خطأ في post_init)
        return

    _error_msg = (
        "⚠️ <b>حدث خطأ غير متوقع.</b>\n"
        "يرجى المحاولة مرة أخرى لاحقاً.\n"
        "إذا استمر الخطأ، تواصل مع الدعم."
    )

    try:
        if update.callback_query:
            # عند الضغط على زر — نُظهر تنبيهاً popup صغيراً
            await update.callback_query.answer(
                "⚠️ حدث خطأ. يرجى المحاولة مجدداً.", show_alert=True
            )
        elif update.message:
            # عند رسالة نصية — نُرسل رسالة في المحادثة
            await update.message.reply_text(_error_msg, parse_mode="HTML")
    except Exception as exc:
        logger.error("Failed to send error notification to user: %s", exc)


# ─── Lifecycle Hooks ──────────────────────────────────────────────────────────


async def _on_startup(application: Application) -> None:
    """
    يُستدعى بعد بناء Application وقبل بدء الـ Polling.
    يفتح اتصال قاعدة البيانات إذا كانت مُهيَّأة.
    """
    if db is not None:
        await db.connect()
        logger.info("Database connection established.")
    logger.info("🚀 CINE BOX v6.0 started successfully.")


async def _on_shutdown(application: Application) -> None:
    """
    يُستدعى عند الإيقاف الصحيح (Ctrl+C أو SIGTERM).
    يغلق اتصال قاعدة البيانات بشكل نظيف.
    """
    if db is not None:
        await db.disconnect()
        logger.info("Database connection closed.")
    logger.info("🛑 CINE BOX bot shut down gracefully.")
