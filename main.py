"""
CINE BOX – Main Entry Point
================================================================================
Initializes and runs the Telegram bot using python-telegram-bot v20 in
polling mode.

Configuration applied here:
  • drop_pending_updates=True   → مسح أي Updates عالقة عند بدء التشغيل.
                                  يحل مشكلة "Conflict: terminated by other long poll"
                                  التي تحدث عند إعادة التشغيل أو الانهيار غير المتوقع.
  • timeout=60                  → رفع مهلة Long-Polling إلى 60 ثانية.
                                  يمنع قطع الاتصال على الشبكات البطيئة أو غير المستقرة.
  • allowed_updates             → نحدد Updates المطلوبة فقط لتقليل الضغط.

بنية التشغيل:
  1. التحقق من وجود BOT_TOKEN.
  2. تسجيل أوامر البوت (BotCommand) عبر Telegram API.
  3. تشغيل حلقة Polling الرئيسية.

Usage:
    export BOT_TOKEN="your_token_here"
    export REQUIRED_CHANNEL="@your_channel"    # اختياري
    python main.py
================================================================================
"""

import asyncio
import sys

from core.bot_core import build_application
from core.logger import get_logger

logger = get_logger("cine_box.main")


async def post_init(application) -> None:
    """
    دالة تُستدعى تلقائياً بواسطة Application بعد بدء التشغيل مباشرة.
    تستخدم لتسجيل أوامر البوت وأي تهيئة تتطلب وجود اتصال فعال مع Telegram.
    
    الأوامر المسجلة:
      /start        → القائمة الرئيسية
      /help         → شرح طريقة الاستخدام
      /about        → معلومات عن البوت
      /faq          → الأسئلة الشائعة
      /information  → بيانات تقنية عن البوت (الإصدار، المطور، …)
    """
    from telegram import BotCommand

    commands = [
        BotCommand("start",       "🏠 القائمة الرئيسية"),
        BotCommand("help",        "🛠️ مساعدة وطريقة الاستخدام"),
        BotCommand("about",       "ℹ️ عن البوت"),
        BotCommand("faq",         "❓ الأسئلة الشائعة"),
        BotCommand("information", "🤖 معلومات تقنية عن البوت"),
    ]

    try:
        await application.bot.set_my_commands(commands)
        logger.info("Bot commands registered with Telegram (%d commands).", len(commands))
    except Exception as exc:
        # Non-fatal: إذا فشل التسجيل، تستمر عمليات البوت بشكل طبيعي
        logger.warning("Failed to register bot commands (non-fatal): %s", exc)


def main() -> None:
    """
    نقطة الدخول الرئيسية: بناء التطبيق، تسجيل الأوامر، تشغيل الـ Polling.

    خطوات التنفيذ:
      1. التحقق من BOT_TOKEN — الخروج فوراً إذا لم يُضبط.
      2. build_application() — يبني Application مع كل الـ Handlers.
      3. إعداد post_init — لضمان تنفيذ التهيئة داخل الـ Loop الصحيح.
      4. run_polling() — يشغل حلقة الاستقبال الدائمة.
    """
    logger.info("=" * 60)
    logger.info("  CINE BOX v5.0 — Starting…")
    logger.info("=" * 60)

    # ── 1. التحقق من BOT_TOKEN ─────────────────────────────────────────────────
    from config import config

    if config.BOT_TOKEN in ("YOUR_BOT_TOKEN_HERE", "", None):
        logger.critical(
            "BOT_TOKEN is not configured! "
            "Set the BOT_TOKEN environment variable and restart."
        )
        sys.exit(1)

    # ── 2. بناء التطبيق ────────────────────────────────────────────────────────
    application = build_application()

    # ── 3. إعداد دالة التهيئة (بدلاً من الـ loop اليدوي القديم) ────────────────
    # نربط دالة post_init بالتطبيق؛ سيقوم البوت باستدعائها ذاتياً 
    # فور تشغيل الـ Event Loop الداخلي الخاص به.
    application.post_init = post_init

    # ── 4. حلقة الـ Polling الرئيسية ─────────────────────────────────────────
    logger.info("Starting main polling loop (timeout=60s). Press Ctrl+C to stop.")
    logger.info(
        "Subscription gate: %s",
        f"ENABLED for {config.REQUIRED_CHANNEL}" if config.REQUIRED_CHANNEL else "DISABLED",
    )

    application.run_polling(
        # poll_interval: المدة (بالثواني) بين كل طلب Long-Poll وآخر.
        poll_interval=1.0,

        # timeout: مدة انتظار Long-Poll قبل إعادة المحاولة (ثانية).
        # [✓] مرفوع من 30 إلى 60 لحل مشاكل الاتصال غير المستقر
        timeout=60,

        # drop_pending_updates: تجاهل كل Updates المتراكمة منذ آخر تشغيل.
        # [✓] يحل مشكلة "getUpdates Conflict" عند إعادة التشغيل
        drop_pending_updates=True,

        # allowed_updates: تحديد أنواع Updates المطلوبة فقط.
        allowed_updates=[
            "message",        # الرسائل النصية والملفات
            "callback_query", # نقرات الأزرار الشفافة
            "inline_query",   # استعلامات البحث السريع
        ],
        
        # نترك المكتبة تدير إغلاق الـ Loop بشكل نظيف عند الخروج
        close_loop=True
    )

    logger.info("CINE BOX bot has stopped.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, SystemExit):
        # معالجة الخروج النظيف عند ضغط Ctrl+C
        pass
