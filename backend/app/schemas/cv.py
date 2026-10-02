import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class CVResponse(BaseModel):
    id: uuid.UUID
    file_name: str
    file_type: str
    file_size: int
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CVUploadResponse(BaseModel):
    id: uuid.UUID
    file_name: str
    status: str
    update_profile_requested: bool
    created_at: datetime
    message: str

    model_config = ConfigDict(from_attributes=True)
