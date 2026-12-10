from datetime import datetime
from typing import Literal

from pydantic import BaseModel


WorkStatusValue = Literal["wish", "in_progress", "done", "dropped"]


class WorkStatusRequest(BaseModel):
    status: WorkStatusValue


class WorkStatusResponse(BaseModel):
    work_id: int
    status: WorkStatusValue
    updated_at: datetime


class MyWorkStatus(BaseModel):
    work_id: int
    title: str
    kind: Literal["movie", "book"]
    status: WorkStatusValue
    updated_at: datetime