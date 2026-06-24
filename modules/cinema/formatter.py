from typing import List
from core.utils import escape_html, format_score, truncate_synopsis, clamp_caption
from modules.cinema.models import CinemaModel

_CINEMA_SIGNATURE = "✨ تجربة سينمائية فريدة ✨"

def format_cinema_caption(model: CinemaModel) -> str:
    title = escape_html(model.title)
    orig_title = escape_html(model.original_title or "غير متوفر")
    m_type = "🎬 فيلم" if model.media_type == "movie" else "📺 مسلسل"
    date = escape_html(model.release_date or "غير متوفر")
    score = format_score(model.vote_average, "/10")

    details = ""
    if model.media_type == "movie":
        runtime = f"{model.runtime} دقيقة" if model.runtime else "غير متوفر"
        details = f"• ⏱️ <b>المدة:</b> {runtime}"
    else:
        seasons = f"{model.number_of_seasons} مواسم" if model.number_of_seasons else "غير متوفر"
        episodes = f"{model.number_of_episodes} حلقة" if model.number_of_episodes else "غير متوفر"
        details = f"• 🗓️ <b>المواسم:</b> {seasons}\n• 📊 <b>الحلقات:</b> {episodes}"

    overview = truncate_synopsis(model.overview, max_chars=400)

    lines = [
        f"• {m_type}: <b>{title}</b>",
        f"• 🌍 <b>العنوان الأصلي:</b> {orig_title}",
        f"• 📅 <b>تاريخ الإصدار:</b> {date}",
        f"• ⭐️ <b>التقييم:</b> {score} ✨",
        details,
        f"\n📝 <b>القصة:</b>\n{escape_html(overview)}",
        f"\n{_CINEMA_SIGNATURE}"
    ]

    return clamp_caption("\n".join(lines))

def render_final_template(model: CinemaModel) -> str:
    return format_cinema_caption(model)
