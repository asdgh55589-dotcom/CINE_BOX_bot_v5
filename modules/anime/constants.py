"""
CINE BOX – Anime Module Constants
Anime-specific API parameters, content-rating warnings, and display strings.
"""

# ─── Jikan API paths ──────────────────────────────────────────────────────────

JIKAN_ANIME_SEARCH_PATH = "/anime"
JIKAN_ANIME_TOP_PATH = "/top/anime"

# Fields to request (Jikan returns all by default; kept for documentation)
JIKAN_ANIME_SEARCH_PARAMS = {
    "limit": 10,
    "order_by": "score",
    "sort": "desc",
}

JIKAN_TOP_LIMIT = 10

# ─── Age-rating warning map ───────────────────────────────────────────────────

RATING_WARNINGS = {
    "G": "",
    "PG": "",
    "PG-13": "⚠️ مناسب للمراهقين (13+)",
    "R - 17+": "🔞 محتوى للبالغين (17+)",
    "R+": "🔞 محتوى للبالغين",
    "Rx": "🔞⚠️ محتوى صريح للبالغين فقط",
}

# ─── Status translations ──────────────────────────────────────────────────────

STATUS_MAP = {
    "Finished Airing": "✅ مكتمل",
    "Currently Airing": "🟢 يُعرض الآن",
    "Not yet aired": "🕒 لم يُعرض بعد",
}

# ─── Type translations ────────────────────────────────────────────────────────

TYPE_MAP = {
    "TV": "📺 مسلسل (TV)",
    "Movie": "🎥 فيلم",
    "OVA": "💿 OVA",
    "ONA": "🌐 ONA",
    "Special": "⭐ Special",
    "Music": "🎵 موسيقى",
}

# ─── Source translations ──────────────────────────────────────────────────────

SOURCE_MAP = {
    "Manga": "📖 مانجا",
    "Light novel": "📚 رواية خفيفة",
    "Visual novel": "🎮 رواية مرئية",
    "Game": "🎮 لعبة",
    "Novel": "📗 رواية",
    "Original": "✨ أصلي",
    "Web manga": "🌐 ويب مانجا",
    "Other": "🔷 أخرى",
    "Unknown": "❓ غير معروف",
}
