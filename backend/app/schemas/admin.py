from pydantic import BaseModel, Field, field_validator
from app.models.admin import AdminRole
from app.schemas.common import UTCDatetime


class AdminCreate(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=1, max_length=200)
    role: AdminRole = AdminRole.RECEPTION

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Parol 72 baytdan oshmasligi kerak")
        return value


class AdminResponse(BaseModel):
    id: str
    username: str
    full_name: str
    role: AdminRole
    is_active: bool
    created_at: UTCDatetime

    model_config = {"from_attributes": True}


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    admin: AdminResponse
