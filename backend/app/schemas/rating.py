from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RatingRequest(BaseModel):
    score: int = Field(ge=1, le=5)


class RatingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    work_id: int
    score: int
    created_at: datetime
    updated_at: datetime