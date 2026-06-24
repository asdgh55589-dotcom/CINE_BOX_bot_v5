from typing import List, Optional
from modules.cinema.models import CinemaModel

def parse_cinema_item(raw: dict, media_type: Optional[str] = None) -> CinemaModel:
    m_type = media_type or raw.get("media_type", "movie")

    return CinemaModel(
        tmdb_id=raw.get("id"),
        title=raw.get("title") or raw.get("name") or "بدون عنوان",
        original_title=raw.get("original_title") or raw.get("original_name"),
        media_type=m_type,
        release_date=raw.get("release_date") or raw.get("first_air_date"),
        vote_average=raw.get("vote_average"),
        vote_count=raw.get("vote_count"),
        overview=raw.get("overview"),
        poster_path=raw.get("poster_path"),
        backdrop_path=raw.get("backdrop_path"),
        genres=[], # Will be populated later if needed or from detail call
        status=raw.get("status"),
        runtime=raw.get("runtime"),
        number_of_episodes=raw.get("number_of_episodes"),
        number_of_seasons=raw.get("number_of_seasons"),
        origin_country=raw.get("origin_country", [])
    )

def parse_cinema_list(raw_list: List[dict], media_type: Optional[str] = None) -> List[CinemaModel]:
    return [parse_cinema_item(item, media_type) for item in raw_list if item]
