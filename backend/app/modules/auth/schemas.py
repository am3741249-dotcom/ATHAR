import uuid
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterStudentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    university_id: uuid.UUID | None = None
    major_id: uuid.UUID | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class StudentProfileOut(BaseModel):
    university_id: uuid.UUID | None
    major_id: uuid.UUID | None
    target_career_path_id: uuid.UUID | None


class UserOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    profile: StudentProfileOut | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    csrf_token: str
    user: UserOut
