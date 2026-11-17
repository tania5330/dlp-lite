from pydantic import BaseModel, EmailStr


class UserCreate(BaseModel):
    email: EmailStr
    username: str
    password: str
    organization_id: int | None = None
    roles: list[str] = ["analista_soc"]


class UserUpdate(BaseModel):
    username: str | None = None
    is_active: bool | None = None
    roles: list[str] | None = None


class UserRead(BaseModel):
    id: int
    email: EmailStr
    username: str
    is_active: bool
    organization_id: int | None
    roles: list[str]

    model_config = {"from_attributes": True}
