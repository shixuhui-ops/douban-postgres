from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class ReviewCreate(BaseModel):
    content: str = Field(min_length=1, max_length=1000)

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("review content must not be blank")
        return value


class ReviewUpdate(ReviewCreate):
    pass


class ReviewResponse(BaseModel):
    id: int
    work_id: int
    content: str
    created_at: datetime
    updated_at: datetime