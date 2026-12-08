from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr

from ..constants import TOKEN_LIFETIME
from .common import NonEmptyText


class UserDetails(BaseModel):
    name: NonEmptyText
    lastname: NonEmptyText
    email: EmailStr


class UserInput(UserDetails):
    password: SecretStr = Field(min_length=8, max_length=1024)


class User(UserDetails):
    model_config = ConfigDict(from_attributes=True)

    id: int


class AccessToken(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = int(TOKEN_LIFETIME.total_seconds())
