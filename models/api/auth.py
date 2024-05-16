from pydantic import BaseModel
from datetime import datetime


class BaseTokenInfo(BaseModel):
    sub: str
    exp: datetime
    iat: datetime


class AccessTokenInfo(BaseTokenInfo):
    role: str


class UserToken(BaseModel):
    token_type: str
    access_token: str
    refresh_token: str


class AuthBody(BaseModel):
    email: str
    password: str
