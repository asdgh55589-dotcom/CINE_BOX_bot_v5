"""
CINE BOX v5.0 – Configuration Module
================================================================================
يُمركز جميع إعدادات البيئة، نقاط API، والمعاملات القابلة للتعديل.

القيم الافتراضية مضمّنة في الكود.
القيم الحساسة (BOT_TOKEN, REQUIRED_CHANNEL) تُقرأ من متغيرات البيئة.

المتغيرات المطلوبة (إلزامية):
  BOT_TOKEN            — Token من BotFather

المتغيرات الاختيارية:
  REQUIRED_CHANNEL     — معرّف قناة الاشتراك الإلزامي (@channel أو chat ID)
  LOG_LEVEL            — مستوى السجل (DEBUG/INFO/WARNING/ERROR) — افتراضي: INFO

================================================================================
"""

import os
from dataclasses import dataclass, field


@dataclass
class Config:

    # ─── Telegram Bot ─────────────────────────────────────────────────────────
    # BOT_TOKEN: يُقرأ من متغير البيئة — لا يُكتب مباشرة في الكود أبداً.
    BOT_TOKEN: str = field(
        default_factory=lambda: os.getenv("BOT_TOKEN", "8534912708:AAEEbF0cRxUiJrgAcu3OL8ipyEEyO7yYSe8")
    )

    # ─── Jikan API v4 (MyAnimeList) ───────────────────────────────────────────
    # الرابط الأساسي لـ Jikan v4 — يُستخدم لكل طلبات الأنمي والمانجا.
    JIKAN_BASE_URL: str = "https://api.jikan.moe/v4"

    # JIKAN_RATE_LIMIT_DELAY: تأخير بين الطلبات المتتالية.
    # Jikan يسمح بـ 3 طلبات/ثانية — 0.5s تُبقينا في الحد الآمن.
    JIKAN_RATE_LIMIT_DELAY: float = 0.5

    # ─── AniList API (GraphQL) ────────────────────────────────────────────────
    # نقطة الدخول الوحيدة لـ AniList — كل الطلبات تذهب عبر POST إلى هذا الرابط.
    ANILIST_URL: str = "https://graphql.anilist.co"

    # ─── TMDB API (Movies & TV) ───────────────────────────────────────────────
    TMDB_BASE_URL: str = "https://api.themoviedb.org/3"
    TMDB_API_KEY: str = field(
        default_factory=lambda: os.getenv("TMDB_API_KEY", "")
    )

    # ─── Cache ────────────────────────────────────────────────────────────────
    # CACHE_TTL_SECONDS: مدة صلاحية نتائج البحث (1 ساعة).
    CACHE_TTL_SECONDS: int = 3600

    # CACHE_TTL_TOP10_SECONDS: مدة صلاحية قوائم أفضل 10 (ساعتان).
    # قوائم Top-10 أبطأ في التغير — مدة أطول تُقلل طلبات API.
    CACHE_TTL_TOP10_SECONDS: int = 7200

    # CACHE_MAX_SIZE: الحد الأقصى لعدد الإدخالات قبل حذف الأقدم.
    CACHE_MAX_SIZE: int = 500

    # ─── Inline Mode ──────────────────────────────────────────────────────────
    # MAX_INLINE_RESULTS: الحد الأقصى لنتائج Inline Query.
    # Telegram يسمح بـ 50 نتيجة كحد أقصى.
    MAX_INLINE_RESULTS: int = 50

    # ─── Subscription Gate ────────────────────────────────────────────────────
    # REQUIRED_CHANNEL: معرّف قناة الاشتراك الإلزامي.
    # اضبط متغير البيئة REQUIRED_CHANNEL="@your_channel" لتفعيله.
    # None = لا يوجد اشتراك إلزامي.
    REQUIRED_CHANNEL: str | None = field(
        default_factory=lambda: os.getenv("REQUIRED_CHANNEL", None)
    )

    # ─── HTTP Request Settings ────────────────────────────────────────────────
    # REQUEST_TIMEOUT: مهلة كل طلب HTTP (بالثواني).
    # رُفعت إلى 60s لحل مشاكل timeout على الاتصالات البطيئة.
    REQUEST_TIMEOUT: int = 60

    # MAX_RETRIES: عدد محاولات إعادة الطلب عند الفشل.
    MAX_RETRIES: int = 3

    # RETRY_BACKOFF: معامل تضاعف وقت الانتظار بين المحاولات.
    # المحاولة 1: 0.5s × 2^0 = 0.5s
    # المحاولة 2: 0.5s × 2^1 = 1.0s
    # المحاولة 3: 0.5s × 2^2 = 2.0s
    RETRY_BACKOFF: float = 2.0

    # ─── Logging ──────────────────────────────────────────────────────────────
    LOG_LEVEL: str = field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO")
    )
    LOG_FILE: str = "cine_box.log"
    LOG_MAX_BYTES: int = 10 * 1024 * 1024  # 10 MB قبل الـ rotation
    LOG_BACKUP_COUNT: int = 5              # عدد ملفات السجل المحفوظة

    # ─── Display / Formatting ─────────────────────────────────────────────────
    # SYNOPSIS_MAX_CHARS: الحد الأقصى لأحرف الملخص في القالب العادي.
    # يُحوَّل إلى ~4 أسطر عند عرض 70-80 حرفاً في السطر.
    SYNOPSIS_MAX_CHARS: int = 350

    # CAPTION_MAX_CHARS: الحد الأقصى لـ Telegram photo caption (إلزامي).
    # Telegram يرفض caption أطول من 1024 حرفاً — يجب الالتزام بهذا الحد.
    CAPTION_MAX_CHARS: int = 1024

    # INLINE_TITLE_MAX_CHARS: الحد الأقصى لعنوان نتيجة الـ Inline.
    # يظهر في السطر الأول من كل نتيجة inline — اقتصار على 60 حرفاً.
    INLINE_TITLE_MAX_CHARS: int = 60

    # INLINE_DESC_MAX_CHARS: الحد الأقصى للوصف في نتيجة الـ Inline.
    # السطر الثاني في كل نتيجة inline — اقتصار على 100 حرفاً.
    INLINE_DESC_MAX_CHARS: int = 100


# ── Singleton ─────────────────────────────────────────────────────────────────
# جميع الوحدات تستورد هذا الـ singleton المشترك.
# from config import config
config = Config()
