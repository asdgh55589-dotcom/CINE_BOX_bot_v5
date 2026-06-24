import hashlib
from typing import List
from telegram import (
    InlineKeyboardButton, InlineKeyboardMarkup, InlineQueryResultArticle,
    InlineQueryResultPhoto, InputTextMessageContent
)
from config import config
from core.logger import get_logger
from modules.cinema.fetcher import fetch_cinema_search
from modules.cinema.formatter import render_final_template
from modules.cinema.parser import parse_cinema_list

logger = get_logger(__name__)
_PLACEHOLDER_THUMB = "https://i.imgur.com/5PNOIJG.png"

def _make_result_id(section: str, item_id: int | str, title: str) -> str:
    raw = f"{section}:{item_id}:{title}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()

async def search_cinema_inline(query: str) -> List:
    raw_list = await fetch_cinema_search(query, limit=config.MAX_INLINE_RESULTS)
    if not raw_list: return []
    models = parse_cinema_list(raw_list)
    results = []
    for m in models[:config.MAX_INLINE_RESULTS]:
        try:
            caption = render_final_template(m)
            result_id = _make_result_id("cinema", m.tmdb_id, m.title)
            title = f"{m.title} ({m.release_date[:4] if m.release_date else 'N/A'})"
            desc = f"{'🎬 فيلم' if m.media_type == 'movie' else '📺 مسلسل'} • ⭐ {m.vote_average}/10"

            kb = InlineKeyboardMarkup([[InlineKeyboardButton("🌍 TMDB", url=m.url)]])

            if m.image_url:
                results.append(InlineQueryResultPhoto(
                    id=result_id, photo_url=m.image_url, thumbnail_url=m.image_url,
                    title=title, description=desc, caption=caption, parse_mode="HTML", reply_markup=kb
                ))
            else:
                results.append(InlineQueryResultArticle(
                    id=result_id, title=title, description=desc,
                    input_message_content=InputTextMessageContent(caption, parse_mode="HTML"),
                    thumbnail_url=_PLACEHOLDER_THUMB, reply_markup=kb
                ))
        except Exception as exc:
            logger.error(f"Error building cinema inline result: {exc}")
            continue
    return results
