from telegram import Update
from telegram.ext import ContextTypes
from core.logger import get_logger
from modules.cinema.fetcher import fetch_cinema_search, fetch_cinema_by_id, fetch_top_cinema
from modules.cinema.parser import parse_cinema_list, parse_cinema_item
from modules.cinema.formatter import render_final_template
from modules.shared.constants import (
    MSG_API_ERROR, MSG_NO_RESULTS, MSG_SEARCHING, MSG_SHORT_QUERY,
    MSG_RESULTS_HEADER, build_search_results_keyboard, build_result_keyboard,
    build_section_keyboard, build_top10_results_keyboard
)
from modules.shared.subscription import check_subscription

logger = get_logger(__name__)
_SECTION = "cinema"

async def handle_cinema_section(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    if not await check_subscription(update, context): return
    context.user_data["current_section"] = _SECTION
    msg = "<b>قسم السينما 🎬 (أفلام ومسلسلات)\nاكتب اسم العمل للبحث</b>"
    try:
        await query.edit_message_text(msg, parse_mode="HTML", reply_markup=build_section_keyboard(_SECTION))
    except:
        await query.message.reply_text(msg, parse_mode="HTML", reply_markup=build_section_keyboard(_SECTION))

async def handle_cinema_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text.strip()
    if len(text) < 2:
        await update.message.reply_text(MSG_SHORT_QUERY, parse_mode="HTML")
        return
    status_msg = await update.message.reply_text(MSG_SEARCHING.format(query=text), parse_mode="HTML")
    raw_list = await fetch_cinema_search(text)
    try: await status_msg.delete()
    except: pass
    if raw_list is None:
        await update.message.reply_text(MSG_API_ERROR, parse_mode="HTML")
        return
    models = parse_cinema_list(raw_list)
    if not models:
        await update.message.reply_text(MSG_NO_RESULTS.format(query=text), parse_mode="HTML")
        return
    buttons = []
    for m in models[:10]:
        icon = "🎬" if m.media_type == "movie" else "📺"
        label = f"{icon} {m.title} ({m.release_date[:4] if m.release_date else 'N/A'})"
        buttons.append((label, f"detail_cinema:{m.media_type}:{m.tmdb_id}"))
    await update.message.reply_text(MSG_RESULTS_HEADER, parse_mode="HTML", reply_markup=build_search_results_keyboard(buttons))

async def handle_cinema_detail(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer("⏳ جاري التحميل...")
    parts = query.data.split(":")
    m_type, tmdb_id = parts[1], int(parts[2])
    raw = await fetch_cinema_by_id(tmdb_id, m_type)
    if not raw: return
    model = parse_cinema_item(raw, m_type)
    caption = render_final_template(model)

    from core.database import db
    item_id = f"{m_type}:{tmdb_id}"
    is_fav = await db.is_favorite(update.effective_user.id, _SECTION, item_id) if db else False

    keyboard = build_result_keyboard(
        model.url, None,
        section=_SECTION,
        item_id=item_id,
        is_fav=is_fav
    )
    if model.image_url:
        try:
            await query.message.reply_photo(model.image_url, caption=caption, parse_mode="HTML", reply_markup=keyboard)
            return
        except: pass
    await query.message.reply_text(caption, parse_mode="HTML", reply_markup=keyboard)

async def handle_cinema_top10(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    raw_list = await fetch_top_cinema("movie") # Default to movies for now
    if not raw_list: return
    models = parse_cinema_list(raw_list, "movie")
    lines = ["🏆 <b>أفضل الأفلام الرائجة حالياً</b>\n━━━━━━━━━━━━━━━━━━"]
    for i, m in enumerate(models[:10]):
        lines.append(f"{i+1}. <b>{m.title}</b> ({m.release_date[:4] if m.release_date else 'N/A'})")
    await query.edit_message_text("\n".join(lines), parse_mode="HTML", reply_markup=build_top10_results_keyboard(_SECTION))
