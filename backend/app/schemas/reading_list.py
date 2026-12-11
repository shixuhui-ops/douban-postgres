from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class ReadingListCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("list name must not be blank")
        return value


class ReadingListUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("list name cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("list name must not be blank")
        return value


class ListItemCreate(BaseModel):
    work_id: int = Field(gt=0)
    recommendation: str | None = Field(default=None, max_length=500)
    position: int = Field(default=0, ge=0)


class ListItemUpdate(BaseModel):
    recommendation: str | None = Field(default=None, max_length=500)
    position: int | None = Field(default=None, ge=0)

    @field_validator("position")
    @classmethod
    def position_must_not_be_null(cls, value: int | None) -> int:
        if value is None:
            raise ValueError("position cannot be null")
        return value


class ListItemResponse(BaseModel):
    work_id: int
    title: str
    kind: str
    recommendation: str | None
    position: int
    added_at: datetime


class ReadingListResponse(BaseModel):
    id: int
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime
    items: list[ListItemResponse] = []
