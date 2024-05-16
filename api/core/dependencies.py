import os
from typing import Dict, List, Union
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import ExpiredSignatureError, InvalidTokenError


from core.exceptions import (
    CREDENTIALS_EXCEPTION,
    ROLE_EXCEPTION,
)

bearer_scheme = HTTPBearer()


def verify_token(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> Dict[str, Union[str, List[str]]]:
    from auth.jwt import decode_token

    if credentials is None:
        print("No token")
        raise CREDENTIALS_EXCEPTION

    try:
        token = decode_token(credentials.credentials)
        return token

    except ExpiredSignatureError:
        print("Expired token")
        raise CREDENTIALS_EXCEPTION

    except InvalidTokenError as e:
        print(e)
        raise CREDENTIALS_EXCEPTION


def get_user_id(user_token: Dict[str, str] = Depends(verify_token)) -> str:
    return user_token.get("sub", "")


def get_roles(user_token: Dict[str, List[str]] = Depends(verify_token)) -> List[str]:
    return user_token.get("roles", [])


def data_role(user_token: str = Depends(get_roles)) -> bool:
    if "data" not in user_token:
        raise ROLE_EXCEPTION

    return "data" in user_token


def task_role(user_token: str = Depends(get_roles)) -> bool:
    if "task" not in user_token:
        raise ROLE_EXCEPTION

    return "task" in user_token


def admin_role(user_token: str = Depends(get_roles)) -> bool:
    if "admin" not in user_token:
        raise ROLE_EXCEPTION

    return "admin" in user_token


def provision_post_role(token: str) -> bool:
    return token == os.getenv("PROVISION_POST_PASSWORD")
