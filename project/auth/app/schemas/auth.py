import uuid

from pydantic import BaseModel, ConfigDict
from pydantic import Field

class UserIn(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str = Field(..., min_length=8, max_length=64)
    password: str = Field(..., min_length=8, max_length=64)
    role: str = Field(default="user")
    tg_chat_id: str | None = Field(default=None, max_length=64)

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id:uuid.UUID
    username: str
    role: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
