import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(StrictSchema):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(StrictSchema):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserProfileResponse(StrictSchema):
    user_id: uuid.UUID
    email: EmailStr
    role: Literal["user", "auditor", "admin"]


class AuthTokenResponse(StrictSchema):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserProfileResponse
