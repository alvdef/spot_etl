from typing import List, Optional
import json
import base64
import os
import jwt
from datetime import datetime, timedelta

from api.models.auth import UserToken


# config
API_ALGORITHM = os.getenv("API_ALGORITHM") or "HS256"
API_ACCESS_TOKEN_EXPIRE_MINUTES = (
    int(os.getenv("API_ACCESS_TOKEN_EXPIRE_MINUTES")) or 24 * 60  # type: ignore
)  # 24 hours
API_REFRESH_TOKEN_EXPIRE_MINUTES = (
    int(os.getenv("API_REFRESH_TOKEN_EXPIRE_MINUTES")) or 60 * 24 * 30  # type: ignore
)  # 30 days
API_SECRET_KEY = os.getenv("API_SECRET_KEY")
if API_SECRET_KEY is None:
    raise BaseException("Missing API_SECRET_KEY env var.")


def create_refresh_token(id: str) -> str:
    refresh_token_expires = timedelta(minutes=API_REFRESH_TOKEN_EXPIRE_MINUTES)
    data = {"sub": id}
    return __create_jwt_token(data=data, expires_delta=refresh_token_expires)


# Create token for an email
def create_access_token(id: str, roles: List[str]) -> str:
    access_token_expires = timedelta(minutes=API_ACCESS_TOKEN_EXPIRE_MINUTES)
    print(roles)
    data = {"sub": id, "roles": roles}
    return __create_jwt_token(data=data, expires_delta=access_token_expires)


# decodes jwt token
def decode_token(token: str) -> dict:
    return jwt.decode(token, API_SECRET_KEY, algorithms=[API_ALGORITHM])


def read_payload(token: str) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid token format")

    payload = parts[1]
    padding_needed = 4 - len(payload) % 4
    payload += "=" * padding_needed
    decoded_payload = base64.urlsafe_b64decode(payload).decode("utf-8")
    return json.loads(decoded_payload)


# encodes the token with the data and an expiracy date
def __create_jwt_token(*, data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)

    to_encode.update(
        {
            "exp": expire,
            "iat": datetime.utcnow(),
        }
    )
    encoded_jwt = jwt.encode(to_encode, API_SECRET_KEY, algorithm=API_ALGORITHM)
    return encoded_jwt


def create_token_response(user: dict) -> UserToken:
    access_token = create_access_token(user["id"], user["roles"])
    refresh_token = create_refresh_token(user["id"])
    return UserToken(
        token_type="bearer",
        access_token=access_token,
        refresh_token=refresh_token,
    )
