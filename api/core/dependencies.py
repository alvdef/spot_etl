import os
from typing import Annotated, Dict, List, Union
from fastapi import Depends
from fastapi.security import OAuth2AuthorizationCodeBearer
from jwt import ExpiredSignatureError, InvalidTokenError


from core.exceptions import (
    BAD_REQUEST_EXCEPTION,
    EXPIRED_TOKEN_EXCEPTION,
    ROLE_EXCEPTION,
)

oauth2_scheme = OAuth2AuthorizationCodeBearer(
    authorizationUrl="https://accounts.google.com/o/oauth2/v2/auth",
    tokenUrl="/auth/validate",
    refreshUrl="/auth/refresh",
    description="OAuth2 authorization code bearer. Uses Google OpenID Connect and local login.",
)


def verify_token(
    user_token: Annotated[str, Depends(oauth2_scheme)]
) -> Dict[str, Union[str, List[str]]]:
    from auth.jwt import decode_token

    if user_token is None:
        print("No token")
        raise BAD_REQUEST_EXCEPTION

    try:
        token = decode_token(user_token)
        return token

    except ExpiredSignatureError:
        print("Expired token")
        raise EXPIRED_TOKEN_EXCEPTION

    except InvalidTokenError as e:
        print(e)
        raise BAD_REQUEST_EXCEPTION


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
