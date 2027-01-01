import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MessageCreateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    attachment_key: str | None = Field(default=None, max_length=512)


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID
    sender_user_id: uuid.UUID
    sender_role: str
    body: str
    attachment_key: str | None
    created_at: datetime
