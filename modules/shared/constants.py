"""
CINE BOX – Shared Constants & Navigation Handlers
Contains:
  • All callback-data string constants.
  • Global UI text (welcome, help, about, faq, section prompts).
  • /start /help /about /faq command handlers.
  • Navigation callbacks (back to main menu, top-10 sub-menu).
  • get_category_emoji() — colour-coded section emoji.
  • build_search_results_keyboard() — the new single-message button UI.
"""

import re
from typing import List, Optional, Tuple

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from core.logger import get_logger
from core.utils import trim_title

logger = get_logger(__name__)

# ─── Callback data constants ──────────────────────────────────────────────────

CB_ANIME    = "section_anime"
CB_MANGA    = "section_manga"
CB_MANHWA   = "section_manhwa"
CB_MANHUA   = "section_manhua"
CB_CINEMA   = "section_cinema"

CB_TOP10_MENU   = "top10_menu"
CB_TOP10_ANIME  = "top10_anime"
CB_TOP10_MANGA  = "top10_manga"
CB_TOP10_MANHWA = "top10_manhwa"
CB_TOP10_MANHUA = "top10_manhua"
CB_TOP10_CINEMA = "top10_cinema"
CB_MY_FAVORITES = "my_favorites"
CB_TOGGLE_FAV  = "toggle_fav"

CB_BACK_MAIN = "back_main"
CB_INFORMATION = "information"   # [✓] جديد: زر/أمر معلومات البوت التقنية

# ─── Inline-mode prefix constants ────────────────────────────────────────────

PREFIX_ANIME  = "AN"
PREFIX_MANGA  = "MG"
PREFIX_MANHWA = "MW"
PREFIX_MANHUA = "MH"
PREFIX_CINEMA = "CI"

ALL_PREFIXES = {PREFIX_ANIME, PREFIX_MANGA, PREFIX_MANHWA, PREFIX_MANHUA, PREFIX_CINEMA}

# ─── Section display metadata ─────────────────────────────────────────────────

SECTION_META = {
    "anime":   {"emoji": "🎬", "label": "أنمي",            "prefix": PREFIX_ANIME},
    "manga":   {"emoji": "📖", "label": "مانجا",           "prefix": PREFIX_MANGA},
    "manhwa":  {"emoji": "🇰🇷", "label": "مانهوا كورية",  "prefix": PREFIX_MANHWA},
    "manhua":  {"emoji": "🇨🇳", "label": "مانهوا صينية",  "prefix": PREFIX_MANHUA},
}

# ─── Category colour emoji map ────────────────────────────────────────────────

_CATEGORY_EMOJI: dict[str, str] = {
    "anime":   "🟦",
    "manga":   "🟨",
    "manhwa":  "🟥",
    "manhua":  "⬛",
}


def get_category_emoji(category: str) -> str:
    """
    Return the colour-coded square emoji for a given section category.

    Args:
        category: One of "anime", "manga", "manhwa", "manhua" (case-insensitive).

    Returns:
        The matching emoji square, or "🔲" as a neutral fallback.
    """
    return _CATEGORY_EMOJI.get(category.lower().strip(), "🔲")


# ─── Season extraction helper ─────────────────────────────────────────────────

_SEASON_PATTERNS = [
    re.compile(r"\bSeason\s*(\d+)\b", re.IGNORECASE),
    re.compile(r"\b(\d+)(?:st|nd|rd|th)\s+Season\b", re.IGNORECASE),
    re.compile(r"\bS(\d{1,2})\b"),
    re.compile(r"\bPart\s*(\d+)\b", re.IGNORECASE),
    re.compile(r"\b(\d+)(?:st|nd|rd|th)\s+Cour\b", re.IGNORECASE),
    re.compile(r"\bII\b"),   # detect roman numerals II, III
    re.compile(r"\bIII\b"),
]

_ROMAN_NUMERALS = {"II": 2, "III": 3, "IV": 4, "V": 5}


def extract_season_number(title: str) -> Optional[int]:
    """
    Attempt to extract a season/part number from an anime title string.

    Handles patterns like:
        "Naruto: Shippuden Season 2"
        "Attack on Titan 3rd Season"
        "Re:Zero Part 2"
        "Sword Art Online II"

    Returns:
        Integer season number, or None if not detected.
    """
    if not title:
        return None

    for pattern in _SEASON_PATTERNS[:5]:
        match = pattern.search(title)
        if match:
            try:
                return int(match.group(1))
            except (IndexError, ValueError):
                pass

    # Roman numeral check
    for roman, value in _ROMAN_NUMERALS.items():
        if re.search(rf"\b{roman}\b", title):
            return value

    return None


# ─── Button label builders ────────────────────────────────────────────────────


def build_anime_button_label(
    title: str,
    media_type: Optional[str],
    score: Optional[float],
    title_trimmed_len: int = 28,
) -> str:
    """
    Compose the display label for a single anime result button.

    Format: [🟦] [Title] ([Season N | Type]) [Score ✨]

    Args:
        title: Raw anime title.
        media_type: Jikan type string ("TV", "Movie", "OVA", …).
        score: Numeric score (0–10) or None.
        title_trimmed_len: Max characters allowed for the title portion.

    Returns:
        Formatted button label string.
    """
    color = get_category_emoji("anime")
    short_title = trim_title(title, max_len=title_trimmed_len)

    # Season or type detail
    season_num = extract_season_number(title)
    if media_type and media_type.upper() == "TV" and season_num and season_num > 1:
        detail = f"S{season_num}"
    elif media_type:
        type_labels = {
            "TV": "TV", "Movie": "فيلم", "OVA": "OVA",
            "ONA": "ONA", "Special": "Sp", "Music": "Music",
        }
        detail = type_labels.get(media_type, media_type)
    else:
        detail = "TV"

    # Score
    if score and score > 0:
        score_str = f"{score:.1f}✨"
    else:
        score_str = "N/A✨"

    return f"{color} {short_title} ({detail}) {score_str}"


def build_manga_button_label(
    title: str,
    media_type: Optional[str],
    score: Optional[float],
    title_trimmed_len: int = 28,
) -> str:
    """Compose the display label for a manga result button."""
    color = get_category_emoji("manga")
    short_title = trim_title(title, max_len=title_trimmed_len)
    type_str = media_type or "مانجا"
    if score and score > 0:
        score_str = f"{score:.1f}✨"
    else:
        score_str = "N/A✨"
    return f"{color} {short_title} ({type_str}) {score_str}"


def build_manhwa_button_label(
    title: str,
    score: Optional[int],
    title_trimmed_len: int = 28,
) -> str:
    """Compose the display label for a manhwa result button."""
    color = get_category_emoji("manhwa")
    short_title = trim_title(title, max_len=title_trimmed_len)
    if score and score > 0:
        score_str = f"{score}%✨"
    else:
        score_str = "N/A✨"
    return f"{color} {short_title} (مانهوا) {score_str}"


def build_manhua_button_label(
    title: str,
    score: Optional[int],
    title_trimmed_len: int = 28,
) -> str:
    """Compose the display label for a manhua result button."""
    color = get_category_emoji("manhua")
    short_title = trim_title(title, max_len=title_trimmed_len)
    if score and score > 0:
        score_str = f"{score}%✨"
    else:
        score_str = "N/A✨"
    return f"{color} {short_title} (مانها) {score_str}"


# ─── Search results keyboard builder ─────────────────────────────────────────


def build_search_results_keyboard(
    buttons: List[Tuple[str, str]],
) -> InlineKeyboardMarkup:
    """
    Build the single-message results keyboard from a list of (label, callback_data) tuples.

    Each result occupies one full-width row for readability.

    Args:
        buttons: List of (button_label, callback_data) pairs.

    Returns:
        InlineKeyboardMarkup with one button per row.
    """
    keyboard = [
        [InlineKeyboardButton(text=label, callback_data=cb_data)]
        for label, cb_data in buttons
    ]
    keyboard.append(
        [InlineKeyboardButton("🔙 العودة للقائمة الرئيسية", callback_data=CB_BACK_MAIN)]
    )
    return InlineKeyboardMarkup(keyboard)


# ─── Welcome message ──────────────────────────────────────────────────────────

WELCOME_TEXT = (
    "🌟 <b>مرحبًا بك في CINE BOX</b>\n\n"
    "وجهتك الأولى والأقوى لاستكشاف عالم:\n"
    "🎬 الأنمي الياباني | 📖 المانجا اليابانية\n"
    "🇰🇷 المانهوا الكورية | 🇨🇳 المانهوا الصينية\n"
    "ابحث 🔎 • تصفّح 📂 • واكتشف تفاصيل أعمالك المفضلة بسهولة وسرعة ⚡\n"
    "━━━━━━━━━━━━━━━━━━\n"
    "🔍 <b>طرق البحث المتاحة</b>\n\n"
    "1️⃣ <b>البحث السريع (Inline Search)</b>\n"
    "استخدم:\n"
    "<code>@CINE_BOXBOT</code> ثم الاختصار + اسم العمل\n"
    "📌 اكتب <code>/help</code> لمعرفة التفاصيل الكاملة.\n\n"
    "2️⃣ <b>نظام التنقل بالأزرار</b>\n"
    "تصفح الأقسام مباشرة عبر الأزرار بالأسفل 👇"
)

# ─── Help message ─────────────────────────────────────────────────────────────

HELP_TEXT = (
    "<b>قسم المساعدة 🛠️</b>\n"
    "━━━━━━━━━━━━━━━━━━\n\n"
    "<b>📌 دليل البحث السريع</b>\n\n"
    "يمكنك البحث مباشرة من أي محادثة في تيليجرام باستخدام الصيغة التالية:\n"
    "<code>@CINE_BOXBOT [اختصار] اسم_العمل</code>\n\n"
    "<b>🔎 رموز الاختصار المتاحة:</b>\n\n"
    "<code>AN</code> ← أنمي (Anime)\n"
    "<code>MG</code> ← مانجا (Manga)\n"
    "<code>MW</code> ← مانهوا كورية (Manhwa)\n"
    "<code>MH</code> ← مانهوا صينية (Manhua)\n\n"
    "━━━━━━━━━━━━━━━━━━\n\n"
    "<b>📝 أمثلة للاستخدام:</b>\n\n"
    "<code>@CINE_BOXBOT AN naruto</code>\n"
    "<code>@CINE_BOXBOT MG one piece</code>\n"
    "<code>@CINE_BOXBOT MW solo leveling</code>\n"
    "<code>@CINE_BOXBOT MH martial peak</code>\n\n"
    "━━━━━━━━━━━━━━━━━━\n\n"
    "<b>💡 نصيحة مهمة:</b>\n\n"
    "احرص على كتابة رمز الاختصار أولاً يليه اسم العمل مباشرة "
    "لضمان ظهور النتائج بدقة وسرعة."
)

# ─── About message ────────────────────────────────────────────────────────────

ABOUT_TEXT = (
    "🎬 <b>CineBox — بوتك الشامل للترفيه والمحتوى المرئي</b>\n"
    "━━━━━━━━━━━━━━━\n\n"
    "📺 <b>يغطي جميع أقسام المحتوى:</b>\n"
    "• 🎥 الأنمي  • 📖 المانجا\n"
    "• 🇰🇷 المانهوا  • 🇨🇳 المانها\n"
    "• 🎞️ الأعمال السينمائية والمسلسلات\n\n"
    "━━━━━━━━━━━━━━━\n"
    "✨ <b>المميزات:</b>\n\n"
    "🔹 <b>مصادر موثوقة ومعتمدة</b>\n"
    "يعتمد على بيانات من AniList و MyAnimeList\n\n"
    "🔹 <b>تنسيق احترافي للمنشورات</b>\n"
    "مظهر أنيق ومنظم جاهز للنشر مباشرة\n\n"
    "🔹 <b>دعم كامل للغتين</b>\n"
    "🇸🇦 العربية | 🇬🇧 الإنجليزية (قريباً)\n\n"
    "🔹 <b>معلومات شاملة ودقيقة</b>\n"
    "تفاصيل كاملة عن أي عمل فني (قصة – تقييم – تصنيفات – "
    "حالة النشر – عدد الحلقات/الفصول والمزيد)\n\n"
    "━━━━━━━━━━━━━━━\n"
    "🎯 <b>مناسب لـ:</b>\n"
    "• عشاق الأنمي والمانجا\n"
    "• منشئي المحتوى الترفيهي\n"
    "• المجموعات الثقافية\n"
    "• الصفحات المهتمة بالمحتوى المرئي\n\n"
    "━━━━━━━━━━━━━━━\n"
    "🤖 <b>ببساطة…</b>\n"
    "CineBox هو مساعدك الذكي لإنشاء محتوى سينمائي منسق بدقة وجمالية عالية ✨"
)

# ─── FAQ message ──────────────────────────────────────────────────────────────

FAQ_TEXT = (
    "<b>الأسئلة الشائعة — CineBox 🎬</b>\n"
    "━━━━━━━━━━━━━━━━━━━\n\n"
    "<b>💡 القسم الأول: الأسئلة العامة</b>\n\n"
    "<blockquote><b>1️⃣ كيف أبحث عن عمل باستخدام البوت؟</b>\n"
    "ببساطة، اكتب اسم <i>الأنمي، المانجا، المانهوا، أو المانها</i> مباشرة في "
    "الدردشة، أو استخدم <b>أوامر البحث المخصصة</b> المدمجة في النظام.</blockquote>\n\n"
    "<blockquote><b>2️⃣ ما هي مصادر المعلومات المعتمدة؟</b>\n"
    "يستمد البوت بياناته من أكبر المنصات العالمية الموثوقة مثل <i>AniList</i> "
    "و <i>MyAnimeList</i> لضمان الدقة.</blockquote>\n\n"
    "<blockquote><b>3️⃣ هل يدعم البوت اللغة العربية؟</b>\n"
    "نعم ✅؛ الواجهة والبحث يدعمان <b>اللغة العربية</b> بالكامل، "
    "مع العمل حالياً على توفير دعم <i>اللغة الإنجليزية</i> قريباً.</blockquote>\n\n"
    "<blockquote><b>4️⃣ هل يمكن استخدام البوت في القنوات والمجموعات؟</b>\n"
    "بالتأكيد 👍؛ البوت <b>متوافق تماماً</b> مع المجموعات والقنوات، "
    "مما يجعله أداة مثالية <i>لمنشئي المحتوى</i>.</blockquote>\n\n"
    "<blockquote><b>5️⃣ هل المعلومات محدثة باستمرار؟</b>\n"
    "نعم، يتم جلب البيانات <b>مباشرة من المصادر الرسمية</b> "
    "وتحديثها بشكل <i>لحظي وفوري</i> لمواكبة كل جديد.</blockquote>\n\n"
    "<blockquote><b>6️⃣ هل يدعم البوت وضع البحث السريع (Inline Mode)؟</b>\n"
    "نعم ✅؛ يمكنك البحث من خلال <b>منشن البوت</b> في أي محادثة أخرى "
    "دون الحاجة للدخول إلى واجهة البوت الخاصة.</blockquote>\n\n"
    "<b>🔎 القسم الثاني: نصائح البحث المتقدم</b>\n\n"
    "<blockquote><b>7️⃣ ماذا أفعل إذا لم يظهر العمل في النتائج؟</b>\n"
    "يُفضل تجربة كتابة <b>الاسم باللغة الإنجليزية</b> أو استخدام "
    "<i>المصطلح الرسمي</i> الدقيق للعمل.</blockquote>\n\n"
    "<blockquote><b>💡 أمثلة توضيحية:</b>\n"
    "✅ <b>بحث صحيح:</b> <i>Naruto • Attack on Titan</i>\n"
    "⚠️ <b>بحث غير دقيق:</b> <i>ناروتو شيبودن كامل مدبلج</i> "
    "(يرجى تجنب الكلمات الوصفية الزائدة).</blockquote>\n\n"
    "<blockquote><b>8️⃣ هل يمكن البحث بجزء من الاسم فقط؟</b>\n"
    "نعم 👍؛ يكفي كتابة <b>كلمة أو كلمتين</b> وسيقوم البوت بعرض "
    "<i>أقرب النتائج المطابقة</i> لطلبك.</blockquote>\n\n"
    "<blockquote><b>9️⃣ لماذا تظهر عدة نتائج متشابهة؟</b>\n"
    "يعود ذلك لوجود <b>مواسم أو نسخ متعددة</b> للعمل (TV / Movie / OVA). "
    "يرجى الاختيار بناءً على <i>النوع وسنة الإصدار</i> الموضحة.</blockquote>\n\n"
    "💬 <b>ملاحظة:</b> للحصول على أفضل تجربة وأدق نتائج، ننصح دائماً "
    "باستخدام <b>الأسماء الرسمية باللغة الإنجليزية</b> عند البحث."
)

# ─── Information message (v5.0) ──────────────────────────────────────────────
# [✓] جديد: /information و زر معلومات البوت التقنية
# يُعرض عند استدعاء /information أو الضغط على زر المعلومات

INFORMATION_TEXT = (
    "🤖 <b>معلومات البوت</b>\n"
    "━━━━━━━━━━━━━━━━━━━\n\n"
    # ── البيانات التقنية — كما طلبها الأمر /information ─────────────────
    # [✓] الاسم الكامل للبوت
    "🤖 <b>الاسم:</b> CINEBOX BOT\n"
    # [✓] اليوزرنيم الرسمي على تيليجرام
    "👾 <b>يوزر البوت:</b> @CINE_BOXBOT\n"
    # [✓] اسم المطور
    "👨‍💻 <b>المطور:</b> Momen Hani\n"
    # [✓] رقم الإصدار الحالي
    "🌪 <b>الإصدار:</b> 5.0\n"
    # [✓] لغة البرمجة المستخدمة
    "📝 <b>لغة البرمجة:</b> Python 3\n"
    # [✓] المكتبة/الإطار المستخدم (Pyrogram كما طلبت التعليمات)
    "📚 <b>النطاق:</b> Pyrogram\n"
    # [✓] خادم الاستضافة
    "📡 <b>الاستضافة على:</b> Koyeb\n\n"
    "━━━━━━━━━━━━━━━━━━━\n"
    "📦 <b>المصادر:</b>\n"
    # مصادر البيانات المستخدمة في البوت
    "• MyAnimeList (Jikan v4 API)\n"
    "• AniList (GraphQL API)\n"
    "• MangaUpdates (BakaUpdates API)\n\n"
    "━━━━━━━━━━━━━━━━━━━\n"
    "🔧 <b>الميزات:</b>\n"
    "• 🎬 بحث الأنمي + تفاصيل كاملة\n"
    "• 📖 بحث المانجا اليابانية\n"
    "• 🇰🇷 بحث المانهوا الكورية\n"
    "• 🇨🇳 بحث المانها الصينية\n"
    "• 🔍 البحث السريع (Inline Mode)\n"
    "• 🏆 قائمة أفضل 10 لكل قسم\n"
    "• 📄 عرض تفاصيل شاملة (Instant View)\n"
    "• 🔞 نظام تحذيرات المحتوى الذكي\n"
)

# ─── Section prompt messages ──────────────────────────────────────────────────

SECTION_PROMPTS = {
    "anime": (
        "<b>قسم: الأنمي 🇯🇵 اليابان\n"
        "اكتب الاسم للبحث</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "<blockquote><u><i>أو استخدم البحث السريع:</i></u>\n"
        "<code>@CINE_BOXBOT AN naruto</code></blockquote>"
    ),
    "manga": (
        "<b>قسم: المانجا 🇯🇵 اليابان\n"
        "اكتب الاسم للبحث</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "<blockquote><u><i>أو استخدم البحث السريع:</i></u>\n"
        "<code>@CINE_BOXBOT MG one piece</code></blockquote>"
    ),
    "manhwa": (
        "<b>قسم: المانهوا 🇰🇷 الكورية\n"
        "اكتب الاسم للبحث</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "<blockquote><u><i>أو استخدم البحث السريع:</i></u>\n"
        "<code>@CINE_BOXBOT MW solo leveling</code></blockquote>"
    ),
    "manhua": (
        "<b>قسم: المانها 🇨🇳 الصينية\n"
        "اكتب الاسم للبحث</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "<blockquote><u><i>أو استخدم البحث السريع:</i></u>\n"
        "<code>@CINE_BOXBOT MH martial peak</code></blockquote>"
    ),
}

# ─── Status / error messages ──────────────────────────────────────────────────

MSG_NO_RESULTS  = "😔 لم يتم العثور على نتائج لـ <b>{query}</b>. جرّب اسماً مختلفاً."
MSG_API_ERROR   = (
    "⚠️ <b>حدث خطأ أثناء الاتصال بالخادم.</b>\n"
    "قد يكون السبب بطء الاتصال أو توقف مؤقت للخدمة.\n"
    "يرجى المحاولة مرة أخرى بعد لحظات."
)
MSG_SEARCHING   = "🔍 جارٍ البحث عن: <b>{query}</b>…"
MSG_SHORT_QUERY = "✏️ يرجى إدخال اسم أطول (حرفان على الأقل)."
MSG_RESULTS_HEADER = "🔍 عثرت لك على هذه النتائج، اختر ما تبحث عنه:"

# ─── Keyboard builders ───────────────────────────────────────────────────────


def build_main_keyboard() -> InlineKeyboardMarkup:
    """Build the main menu inline keyboard."""
    keyboard = [
        [
            InlineKeyboardButton("🎬 أنمي", callback_data=CB_ANIME),
            InlineKeyboardButton("📖 مانجا", callback_data=CB_MANGA),
        ],
        [
            InlineKeyboardButton("🇰🇷 مانهوا", callback_data=CB_MANHWA),
            InlineKeyboardButton("🇨🇳 مانها", callback_data=CB_MANHUA),
        ],
        [
            InlineKeyboardButton("🎥 سينما (أفلام ومسلسلات)", callback_data=CB_CINEMA),
        ],
        [
            InlineKeyboardButton("🔥 أفضل 10 أعمال حاليًا", callback_data=CB_TOP10_MENU),
        ],
        [
            InlineKeyboardButton("⭐ قائمتي المفضلة", callback_data=CB_MY_FAVORITES),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def build_top10_keyboard() -> InlineKeyboardMarkup:
    """Build the Top-10 sub-menu keyboard."""
    keyboard = [
        [InlineKeyboardButton("🎬 أفضل 10 أنميات",         callback_data=CB_TOP10_ANIME)],
        [InlineKeyboardButton("📖 أفضل 10 مانجا",          callback_data=CB_TOP10_MANGA)],
        [InlineKeyboardButton("🇰🇷 أفضل 10 مانهوا كورية", callback_data=CB_TOP10_MANHWA)],
        [InlineKeyboardButton("🇨🇳 أفضل 10 مانهوا صينية", callback_data=CB_TOP10_MANHUA)],
        [InlineKeyboardButton("🎥 أفضل الأفلام الرائجة",    callback_data=CB_TOP10_CINEMA)],
        [InlineKeyboardButton("🔙 العودة للقائمة الرئيسية",    callback_data=CB_BACK_MAIN)],
    ]
    return InlineKeyboardMarkup(keyboard)


def build_section_keyboard(section: str) -> InlineKeyboardMarkup:
    """Build a keyboard shown below section prompts (back button only)."""
    keyboard = [
        [InlineKeyboardButton("🔙 العودة للقائمة الرئيسية", callback_data=CB_BACK_MAIN)],
    ]
    return InlineKeyboardMarkup(keyboard)


def build_result_keyboard(
    official_url: Optional[str],
    trailer_url: Optional[str],
    section: Optional[str] = None,
    item_id: Optional[str] = None,
    is_fav: bool = False,
) -> InlineKeyboardMarkup:
    """
    يبني لوحة المفاتيح أسفل كل بطاقة نتيجة.
    """
    row: List[InlineKeyboardButton] = []
    if official_url:
        row.append(InlineKeyboardButton("🌍 الصفحة الرسمية", url=official_url))
    if trailer_url:
        row.append(InlineKeyboardButton("🎬 الإعلان", url=trailer_url))

    keyboard = [row] if row else []

    if section and item_id:
        fav_text = "❤️ إزالة من المفضلة" if is_fav else "⭐ إضافة للمفضلة"
        keyboard.append([InlineKeyboardButton(fav_text, callback_data=f"{CB_TOGGLE_FAV}:{section}:{item_id}")])

    return InlineKeyboardMarkup(keyboard)

def build_top10_results_keyboard(section: str) -> InlineKeyboardMarkup:
    """Back button shown after a Top-10 list."""
    keyboard = [
        [InlineKeyboardButton("🔙 رجوع لقائمة الأفضل 10", callback_data=CB_TOP10_MENU)],
        [InlineKeyboardButton("🏠 القائمة الرئيسية",        callback_data=CB_BACK_MAIN)],
    ]
    return InlineKeyboardMarkup(keyboard)


# ─── Command handlers ─────────────────────────────────────────────────────────


async def handle_start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start — subscription check then welcome message."""
    from modules.shared.subscription import check_subscription

    context.user_data.pop("current_section", None)
    user = update.effective_user

    logger.info("User %s (%d) triggered /start", user.username or "unknown", user.id)

    # Persist user to DB if enabled
    from core.database import db
    if db is not None:
        try:
            await db.upsert_user(
                user_id=user.id,
                username=user.username,
                first_name=user.first_name,
                last_name=user.last_name,
            )
        except Exception as exc:
            logger.error("DB upsert_user failed: %s", exc)

    # Subscription gate
    if not await check_subscription(update, context):
        return

    await update.message.reply_text(
        text=WELCOME_TEXT,
        parse_mode="HTML",
        reply_markup=build_main_keyboard(),
    )


async def handle_help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command."""
    from modules.shared.subscription import check_subscription

    context.user_data.pop("current_section", None)
    logger.info("User %d triggered /help", update.effective_user.id)

    if not await check_subscription(update, context):
        return

    await update.message.reply_text(
        text=HELP_TEXT,
        parse_mode="HTML",
        reply_markup=build_main_keyboard(),
    )


async def handle_about_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /about command."""
    from modules.shared.subscription import check_subscription

    logger.info("User %d triggered /about", update.effective_user.id)

    if not await check_subscription(update, context):
        return

    await update.message.reply_text(
        text=ABOUT_TEXT,
        parse_mode="HTML",
        reply_markup=build_main_keyboard(),
    )


async def handle_faq_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /faq command."""
    from modules.shared.subscription import check_subscription

    logger.info("User %d triggered /faq", update.effective_user.id)

    if not await check_subscription(update, context):
        return

    await update.message.reply_text(
        text=FAQ_TEXT,
        parse_mode="HTML",
        reply_markup=build_main_keyboard(),
    )


async def handle_information_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle /information command — يعرض البيانات التقنية للبوت.
    """
    from modules.shared.subscription import check_subscription

    logger.info("User %d triggered /information", update.effective_user.id)

    # [✓] بوابة الاشتراك — لا تُعرض المعلومات قبل الاشتراك
    if not await check_subscription(update, context):
        return

    await update.message.reply_text(
        text=INFORMATION_TEXT,
        parse_mode="HTML",
        reply_markup=build_main_keyboard(),
    )


async def handle_back_to_main(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle the 'back to main menu' callback query."""
    query = update.callback_query
    await query.answer()
    context.user_data.pop("current_section", None)
    logger.info("User %d navigated back to main menu.", update.effective_user.id)

    try:
        await query.edit_message_text(
            text=WELCOME_TEXT,
            parse_mode="HTML",
            reply_markup=build_main_keyboard(),
        )
    except Exception:
        await query.message.reply_text(
            text=WELCOME_TEXT,
            parse_mode="HTML",
            reply_markup=build_main_keyboard(),
        )


async def handle_top10_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle the 'Top 10' button — show the sub-menu."""
    query = update.callback_query
    await query.answer()
    context.user_data.pop("current_section", None)
    logger.info("User %d opened Top-10 menu.", update.effective_user.id)

    top10_intro = (
        "🔥 <b>أفضل 10 أعمال حاليًا</b>\n\n"
        "اختر القسم الذي تريد عرض أفضل 10 أعمال فيه 👇"
    )

    try:
        await query.edit_message_text(
            text=top10_intro,
            parse_mode="HTML",
            reply_markup=build_top10_keyboard(),
        )
    except Exception:
        await query.message.reply_text(
            text=top10_intro,
            parse_mode="HTML",
            reply_markup=build_top10_keyboard(),
        )


async def handle_my_favorites(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = update.effective_user.id
    from core.database import db
    if not db: return

    favs = await db.get_favorites(user_id)
    if not favs:
        msg = "<b>قائمتك المفضلة فارغة حالياً ⭐️</b>\nأضف بعض الأعمال لتراها هنا!"
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 العودة", callback_data=CB_BACK_MAIN)]])
        try: await query.edit_message_text(msg, parse_mode="HTML", reply_markup=kb)
        except: await query.message.reply_text(msg, parse_mode="HTML", reply_markup=kb)
        return

    msg = "<b>⭐ قائمتك المفضلة (أحدث 20 عمل)</b>\n━━━━━━━━━━━━━━━━━━"
    buttons = []
    for f in favs:
        section_icons = {"anime": "🎬", "manga": "📖", "manhwa": "🇰🇷", "manhua": "🇨🇳", "cinema": "🎥"}
        icon = section_icons.get(f['section'], "🔹")
        label = f"{icon} {f['title']}"
        cb_data = f"detail_{f['section']}:{f['item_id']}"

        buttons.append([InlineKeyboardButton(label, callback_data=cb_data)])

    buttons.append([InlineKeyboardButton("🔙 العودة للقائمة الرئيسية", callback_data=CB_BACK_MAIN)])
    kb = InlineKeyboardMarkup(buttons)

    try: await query.edit_message_text(msg, parse_mode="HTML", reply_markup=kb)
    except: await query.message.reply_text(msg, parse_mode="HTML", reply_markup=kb)


async def handle_toggle_favorite_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    # Format: toggle_fav:section:item_id
    parts = query.data.split(":")
    section, item_id = parts[1], ":".join(parts[2:])
    user_id = update.effective_user.id

    from core.database import db
    if not db: return

    is_fav = await db.is_favorite(user_id, section, item_id)

    if is_fav:
        await db.remove_favorite(user_id, section, item_id)
        await query.answer("❌ تم الإزالة من المفضلة")
    else:
        title = "عمل فني"
        if query.message.caption:
            first_line = query.message.caption.split("\n")[0]
            title = re.sub(r'•\s*[🎬📺📖🇰🇷🇨🇳🎥]?\s*العنوان:\s*', '', first_line).strip()
            title = re.sub(r'<[^>]+>', '', title)
            title = title.replace("• ", "").strip()
            if ":" in title: title = title.split(":", 1)[-1].strip()

        await db.add_favorite(user_id, section, item_id, title)
        await query.answer("⭐ تم الإضافة إلى المفضلة")

    new_is_fav = not is_fav
    current_kb = query.message.reply_markup.to_dict()['inline_keyboard']
    official_url = None
    trailer_url = None
    for row in current_kb:
        for btn in row:
            if btn.get('text') == "🌍 الصفحة الرسمية": official_url = btn.get('url')
            if btn.get('text') == "🎬 الإعلان": trailer_url = btn.get('url')

    new_kb = build_result_keyboard(official_url, trailer_url, section, item_id, new_is_fav)

    try:
        await query.edit_message_reply_markup(reply_markup=new_kb)
    except:
        pass
