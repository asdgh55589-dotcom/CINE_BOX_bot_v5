"""
CINE BOX – Shared Inline Query Handler
Parses the prefix from the user's inline query and dispatches to the
appropriate module's inline handler.

Query format: @CINE_BOXBOT <PREFIX> <search term>
Examples:
    @CINE_BOXBOT AN naruto
    @CINE_BOXBOT MG one piece
    @CINE_BOXBOT MW solo leveling
    @CINE_BOXBOT MH martial peak
"""

from telegram import (
    InlineQueryResultArticle,
    InputTextMessageContent,
    Update,
)
from telegram.ext import ContextTypes

from core.logger import get_logger
from modules.shared.constants import (
    PREFIX_ANIME,
    PREFIX_MANGA,
    PREFIX_MANHWA,
    PREFIX_MANHUA,
    PREFIX_CINEMA,
)

logger = get_logger(__name__)

# Minimum characters before we start searching (after the prefix)
_MIN_QUERY_LEN = 2

# Help article shown when the query is empty or malformed
_HELP_ARTICLE = InlineQueryResultArticle(
    id="help",
    title="📌 طريقة الاستخدام",
    description="اكتب الاختصار ثم اسم العمل: AN أنمي | MG مانجا | MW مانهوا | MH مانها",
    input_message_content=InputTextMessageContent(
        message_text=(
            "📌 <b>طريقة استخدام البحث السريع:</b>\n\n"
            "<code>@CINE_BOXBOT AN naruto</code> ← أنمي\n"
            "<code>@CINE_BOXBOT MG one piece</code> ← مانجا\n"
            "<code>@CINE_BOXBOT MW solo leveling</code> ← مانهوا كورية\n"
            "<code>@CINE_BOXBOT MH martial peak</code> ← مانها صينية"
        ),
        parse_mode="HTML",
    ),
    thumbnail_url="https://i.imgur.com/5PNOIJG.png",
)


async def handle_inline_query(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Entry point for all inline queries.

    Parses the leading prefix token (AN/MG/MW/MH) and forwards the remaining
    search term to the correct module's inline search function.
    Falls back to a help card if the query is empty or the prefix is unknown.
    """
    query = update.inline_query
    raw = (query.query or "").strip()

    logger.info("Inline query from user %d: '%s'", update.effective_user.id, raw)

    # ── Empty query → show help ───────────────────────────────────────────────
    if not raw:
        await query.answer(
            results=[_HELP_ARTICLE],
            cache_time=30,
            is_personal=False,
        )
        return

    # ── Parse prefix ─────────────────────────────────────────────────────────
    parts = raw.split(maxsplit=1)
    prefix = parts[0].upper()
    search_term = parts[1].strip() if len(parts) > 1 else ""

    # ── Unknown prefix → show help ────────────────────────────────────────────
    if prefix not in {PREFIX_ANIME, PREFIX_MANGA, PREFIX_MANHWA, PREFIX_MANHUA, PREFIX_CINEMA}:
        unknown_article = InlineQueryResultArticle(
            id="unknown_prefix",
            title="❓ اختصار غير معروف",
            description=f"'{prefix}' ليس اختصاراً صالحاً. استخدم: AN | MG | MW | MH | CI",
            input_message_content=InputTextMessageContent(
                message_text=(
                    "❓ <b>اختصار غير معروف:</b> <code>{}</code>\n\n"
                    "الاختصارات الصالحة:\n"
                    "• <code>AN</code> ← أنمي\n"
                    "• <code>MG</code> ← مانجا\n"
                    "• <code>MW</code> ← مانهوا كورية\n"
                    "• <code>MH</code> ← مانها صينية\n"
                    "• <code>CI</code> ← سينما (أفلام ومسلسلات)"
                ).format(prefix),
                parse_mode="HTML",
            ),
        )
        await query.answer(results=[unknown_article], cache_time=10, is_personal=False)
        return

    # ── Short search term → show typing hint ─────────────────────────────────
    if len(search_term) < _MIN_QUERY_LEN:
        section_map = {
            PREFIX_ANIME: ("الأنمي", "AN naruto"),
            PREFIX_MANGA: ("المانجا", "MG one piece"),
            PREFIX_MANHWA: ("المانهوا الكورية", "MW solo leveling"),
            PREFIX_MANHUA: ("المانها الصينية", "MH martial peak"),
            PREFIX_CINEMA: ("السينما", "CI interstellar"),
        }
        sec_label, example = section_map[prefix]
        hint_article = InlineQueryResultArticle(
            id="type_more",
            title=f"🔎 ابحث في {sec_label}",
            description=f"اكتب اسم العمل بعد الاختصار، مثال: {example}",
            input_message_content=InputTextMessageContent(
                message_text=f"🔎 ابحث في <b>{sec_label}</b> مثال:\n<code>@CINE_BOXBOT {example}</code>",
                parse_mode="HTML",
            ),
        )
        await query.answer(results=[hint_article], cache_time=5, is_personal=True)
        return

    # ── Dispatch to the correct module ────────────────────────────────────────
    try:
        if prefix == PREFIX_ANIME:
            from modules.anime.inline_handler import search_anime_inline
            results = await search_anime_inline(search_term)

        elif prefix == PREFIX_MANGA:
            from modules.manga.inline_handler import search_manga_inline
            results = await search_manga_inline(search_term)

        elif prefix == PREFIX_MANHWA:
            from modules.manhwa.inline_handler import search_manhwa_inline
            results = await search_manhwa_inline(search_term)

        elif prefix == PREFIX_MANHUA:
            from modules.manhua.inline_handler import search_manhua_inline
            results = await search_manhua_inline(search_term)

        else:  # PREFIX_CINEMA
            from modules.cinema.inline_handler import search_cinema_inline
            results = await search_cinema_inline(search_term)

    except Exception as exc:
        logger.error(
            "Inline search error for prefix=%s query='%s': %s",
            prefix,
            search_term,
            exc,
            exc_info=True,
        )
        error_article = InlineQueryResultArticle(
            id="error",
            title="⚠️ حدث خطأ",
            description="تعذّر جلب النتائج. يرجى المحاولة مرة أخرى.",
            input_message_content=InputTextMessageContent(
                message_text="⚠️ تعذّر جلب النتائج. يرجى المحاولة مرة أخرى لاحقاً.",
            ),
        )
        await query.answer(results=[error_article], cache_time=5, is_personal=True)
        return

    # ── Answer with results ───────────────────────────────────────────────────
    if not results:
        no_result = InlineQueryResultArticle(
            id="no_results",
            title="😔 لا توجد نتائج",
            description=f"لم يتم العثور على نتائج لـ '{search_term}'",
            input_message_content=InputTextMessageContent(
                message_text=f"😔 لم يتم العثور على نتائج لـ <b>{search_term}</b>.",
                parse_mode="HTML",
            ),
        )
        await query.answer(results=[no_result], cache_time=10, is_personal=True)
        return

    await query.answer(
        results=results,
        cache_time=300,       # 5 minutes inline cache
        is_personal=False,
    )
