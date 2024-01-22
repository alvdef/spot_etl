import os
from fastapi import FastAPI, Request
from jwt import ExpiredSignatureError
from starlette.middleware.sessions import SessionMiddleware
from authlib.integrations.starlette_client import OAuthError

from packages.database.asyncr.app_storage import AsyncAppStorage as AppStorage

from api import logger
from api.exceptions import (
    DATABASE_EXCEPTION,
    EXPIRED_TOKEN_EXCEPTION,
    NON_VALID_USER_EXCEPTION,
    CREDENTIALS_EXCEPTION,
)
from api.models.auth import UserToken
from api.auth.jwt import create_token_response, decode_token, read_payload
from api.auth.config import oauth

auth_app = FastAPI()


# Set up auth middleware
SECRET_KEY = os.getenv("SECRET_KEY")
if SECRET_KEY is None:
    raise Exception("Missing SECRET_KEY")

auth_app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)


@auth_app.get("/login")
async def login(request: Request):
    redirect_uri = request.url_for(
        "validate"
    )  # This creates the url for the /auth endpoint
    return await oauth.google.authorize_redirect(request, redirect_uri)  # type: ignore


@auth_app.get("/validate", response_model=UserToken)
async def validate(request: Request, state: str):
    if not request.session.get("_state_google_" + state):
        request.session["_state_google_" + state] = {
            "data": {"redirect_uri": "postmessage"}
        }
    try:
        token = await oauth.google.authorize_access_token(request)  # type: ignore

    except OAuthError as e:
        logger.error(e)
        raise CREDENTIALS_EXCEPTION

    if "userinfo" not in token:
        payload = read_payload(token["id_token"])
        user_email = payload["email"]
    else:
        user_email = token["userinfo"]["email"]

    try:
        storage = AppStorage(logger=logger)
        user = await storage.get_user(user_email)
        if user is None or user is False:
            logger.error("User not found")
            raise NON_VALID_USER_EXCEPTION

    except Exception as e:
        logger.error(e)
        raise DATABASE_EXCEPTION

    return create_token_response(user)


@auth_app.post("/refresh", response_model=UserToken)
async def refresh(request: Request):
    try:
        form = await request.json()
        if form.get("grant_type") != "refresh_token":
            logger.error("Wrong grant type")
            raise CREDENTIALS_EXCEPTION

        refresh = form.get("refresh_token")
        payload = decode_token(refresh)

    except ExpiredSignatureError as e:
        logger.error(e)
        raise EXPIRED_TOKEN_EXCEPTION

    except Exception as e:
        logger.error(e)
        raise CREDENTIALS_EXCEPTION

    user_id = payload.get("sub")
    if user_id is None:
        raise CREDENTIALS_EXCEPTION

    try:
        storage = AppStorage(logger=logger)
        user = await storage.get_user_by_id(user_id)
        if user is None or user is False:
            raise NON_VALID_USER_EXCEPTION

    except Exception as e:
        logger.error(e)
        raise DATABASE_EXCEPTION

    return create_token_response(user)
