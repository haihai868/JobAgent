import uuid
from datetime import datetime
from typing import List
from pydantic import BaseModel, ConfigDict
from app.schemas.job import JobItemResponse


class SavedJobResponse(BaseModel):
    saved_id: uuid.UUID
    saved_at: datetime
    job: JobItemResponse

    model_config = ConfigDict(from_attributes=True)


class SavedJobListResponse(BaseModel):
    items: List[SavedJobResponse]
    total_items: int
    page: int
    page_size: int
    total_pages: int


class SaveJobActionResponse(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    created_at: datetime
    message: str

    model_config = ConfigDict(from_attributes=True)
