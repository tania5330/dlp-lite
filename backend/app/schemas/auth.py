from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    accessToken: str
    refreshToken: str
    tokenType: str = "bearer"


class UserOut(BaseModel):
    id: int
    email: EmailStr
    username: str
    roles: list[str]
    organizationId: int | None
    isSuperadmin: bool = False

    model_config = {"from_attributes": True}


class LoginResponse(TokenResponse):
    user: UserOut
    organizationId: int | None
