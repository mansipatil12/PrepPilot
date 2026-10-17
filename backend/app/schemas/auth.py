import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
LowerEmail = Annotated[EmailStr, AfterValidator(str.lower)]


class RegisterRequest(BaseModel):
    email: LowerEmail
    # Upper bound guards against hashing very large inputs.
    password: str = Field(min_length=8, max_length=128)
    display_name: DisplayName


class LoginRequest(BaseModel):
    email: LowerEmail
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str
    created_at: datetime


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_agent: str | None
    created_at: datetime
    expires_at: datetime
    current: bool = False


class AuthResponse(BaseModel):
    # The session token itself is only ever sent as an httpOnly cookie.
    user: UserOut
    expires_at: datetime
