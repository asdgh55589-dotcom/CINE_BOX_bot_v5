from dataclasses import dataclass, field
from typing import List, Optional

@dataclass
class CinemaModel:
    tmdb_id: int
    title: str
    original_title: Optional[str] = None
    media_type: str = "movie"  # "movie" or "tv"
    release_date: Optional[str] = None
    vote_average: Optional[float] = None
    vote_count: Optional[int] = None
    overview: Optional[str] = None
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    genres: List[str] = field(default_factory=list)
    status: Optional[str] = None
    runtime: Optional[int] = None  # for movies
    number_of_episodes: Optional[int] = None  # for tv
    number_of_seasons: Optional[int] = None  # for tv
    origin_country: List[str] = field(default_factory=list)

    @property
    def image_url(self) -> Optional[str]:
        if self.poster_path:
            return f"https://image.tmdb.org/t/p/w500{self.poster_path}"
        return None

    @property
    def url(self) -> str:
        return f"https://www.themoviedb.org/{self.media_type}/{self.tmdb_id}"
