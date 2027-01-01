import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.identity.models import UserRole


class AuthSyncRequest(BaseModel):
    requested_role: UserRole = UserRole.TRADER
    full_name: str | None = Field(default=None, max_length=160)
    switch_role: bool = False


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    firebase_uid: str
    role: UserRole
    full_name: str | None
    phone: str | None
    email: str | None
    is_active: bool
    created_at: datetime


class AuthSyncResponse(BaseModel):
    is_new_user: bool
    user: UserRead
