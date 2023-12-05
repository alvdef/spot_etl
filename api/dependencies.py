from typing import Annotated, List
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2AuthorizationCodeBearer
from jwt import ExpiredSignatureError

from api import logger
from api.exceptions import CREDENTIALS_EXCEPTION, EXPIRED_TOKEN_EXCEPTION
from api.auth.jwt import decode_token

oauth2_scheme = OAuth2AuthorizationCodeBearer(
    authorizationUrl='https://accounts.google.com/o/oauth2/v2/auth',
    tokenUrl='/auth/login',
    refreshUrl='/auth/refresh',
    description='OAuth2 authorization code bearer. Uses Google OpenID Connect.'
)

def verify_token(user_token: Annotated[str, Depends(oauth2_scheme)]) -> str:
    if user_token is None:
        raise CREDENTIALS_EXCEPTION
    
    try:
        token = decode_token(user_token)
        return token
    
    except ExpiredSignatureError:
        logger.warning('Expired token')
        # redirect /auth/refresh
        raise EXPIRED_TOKEN_EXCEPTION
    
    except Exception as e:
        logger.error(e)
        raise CREDENTIALS_EXCEPTION


def get_user_id(user_token: str = Depends(verify_token)) -> str:
    return user_token.get('sub', '')


def get_roles(user_token: str = Depends(verify_token)) -> List[str]:
    return user_token.get('roles', [])

def data_role(user_token: str = Depends(get_roles)) -> bool:
    if 'data' not in user_token:
        raise HTTPException(status_code=403, detail="Not authorized. Missing 'data' role.")
    
    return 'data' in user_token


def task_role(user_token: str = Depends(get_roles)) -> bool:
    if 'task' not in user_token:
        raise HTTPException(status_code=403, detail="Not authorized. Missing 'task' role.")
    
    return 'task' in user_token