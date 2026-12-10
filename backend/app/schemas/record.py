from typing import Literal

from app.schemas.rating import RatingResponse
from app.schemas.review import ReviewResponse


class MyRating(RatingResponse):
    title: str
    kind: Literal["movie", "book"]


class MyReview(ReviewResponse):
    title: str
    kind: Literal["movie", "book"]
