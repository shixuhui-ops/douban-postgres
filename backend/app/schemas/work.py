from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class WorkSummary(BaseModel):
    id: int
    kind: Literal["movie", "book"]
    title: str
    original_title: str | None
    release_year: int | None
    cover_url: str | None
    source_rating: float | None
    source_rating_count: int | None
    average_score: float | None
    rating_count: int
    score_1_count: int
    score_2_count: int
    score_3_count: int
    score_4_count: int
    score_5_count: int
    tags: list[str] = Field(default_factory=list)

from datetime import date, datetime


class WorkCredit(BaseModel):
    person_name: str
    role: Literal["director", "author", "actor", "translator", "other"]


class WorkReview(BaseModel):
    id: int
    content: str
    created_at: datetime
    author_name: str
    user_score: int | None
    likes_count: int
    is_source: bool
    source_url: str | None
    liked_by_me: bool = False


class WorkDetail(WorkSummary):
    release_date: date | None
    summary: str | None
    douban_url: str | None
    credits: list[WorkCredit] = Field(default_factory=list)
    reviews: list[WorkReview] = Field(default_factory=list)
