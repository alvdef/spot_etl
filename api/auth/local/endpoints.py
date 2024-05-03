from fastapi import APIRouter, Depends, HTTPException, Request
from jwt import ExpiredSignatureError
from email_validator import validate_email, EmailNotValidError

from auth.jwt import create_token_response, decode_token
from core.dependencies import admin_role
from core.utils import compare_passwords, encrypt_password
from database import AsyncAppStorage, AsyncStorageError

from core.exceptions import (
    DATABASE_EXCEPTION,
    EXPIRED_TOKEN_EXCEPTION,
    INTERNAL_SERVER_EXCEPTION,
    NON_VALID_USER_EXCEPTION,
    CREDENTIALS_EXCEPTION,
)
from models.auth import UserToken

auth_router = APIRouter(
    prefix="/auth",
    tags=["auth"],
)


@auth_router.post("/signup", response_model=UserToken)
async def signup(request: Request):
    try:
        form = await request.json()
        email = form.get("email")
        validate_email(email)
        password = form.get("password")
        if email is None or password is None:
            print("Missing email or password")
            raise CREDENTIALS_EXCEPTION

        storage = AsyncAppStorage()
        user = await storage.get_user(email)
        if user is not None:
            print("User already exists")
            raise CREDENTIALS_EXCEPTION

        hashed_password = encrypt_password(password)
        user = await storage.create_user(email, password=hashed_password.decode())
        if user is None:
            print("Error creating user")
            raise DATABASE_EXCEPTION

    except EmailNotValidError as e:
        print(e)
        raise CREDENTIALS_EXCEPTION
    except AsyncStorageError as e:
        print(e)
        raise DATABASE_EXCEPTION
    except HTTPException as e:
        raise e
    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION

    return create_token_response(user)


@auth_router.post("/login", response_model=UserToken)
async def login(request: Request):
    try:
        form = await request.json()
        email = form.get("email")
        password = form.get("password")
        if email is None or password is None:
            print("Missing email or password")
            raise CREDENTIALS_EXCEPTION

        storage = AsyncAppStorage()
        user = await storage.get_user(email)
        if user is None or user is False:
            print("User not found")
            raise NON_VALID_USER_EXCEPTION

        if not compare_passwords(password, user.get("password")):
            print("Invalid password")
            raise CREDENTIALS_EXCEPTION

    except AsyncStorageError as e:
        print(e)
        raise DATABASE_EXCEPTION
    except HTTPException as e:
        raise e
    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION
    return create_token_response(user)


@auth_router.post("/refresh", response_model=UserToken)
async def refresh(request: Request):
    try:
        form = await request.json()
        if form.get("grant_type") != "refresh_token":
            print("Wrong grant type")
            raise CREDENTIALS_EXCEPTION

        refresh = form.get("refresh_token")
        payload = decode_token(refresh)

        user_id = payload.get("sub")
        if user_id is None:
            raise CREDENTIALS_EXCEPTION

        storage = AsyncAppStorage()
        user = await storage.get_user_by_id(user_id)

        if user is None or user is False:
            raise NON_VALID_USER_EXCEPTION

    except ExpiredSignatureError as e:
        print(e)
        raise EXPIRED_TOKEN_EXCEPTION
    except AsyncStorageError as e:
        print(e)
        raise DATABASE_EXCEPTION
    except HTTPException as e:
        raise e
    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION

    return create_token_response(user)


@auth_router.put("/activate", dependencies=[Depends(admin_role)])
async def admin_activate_user(request: Request):
    try:
        form = await request.json()
        email = form.get("email")
        if email is None:
            print("Missing email")
            raise CREDENTIALS_EXCEPTION

        storage = AsyncAppStorage()
        user = await storage.activate_user(email)
        if user is None:
            print("User not found")
            raise NON_VALID_USER_EXCEPTION

    except AsyncStorageError as e:
        print(e)
        raise DATABASE_EXCEPTION
    except HTTPException as e:
        raise e
    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION

    return {"message": "User activated"}
