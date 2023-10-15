from fastapi import HTTPException, Header
from typing import Annotated


async def verify_token(user_token: str):
    if user_token == "fake-super-secret-token":
        raise HTTPException(status_code=400, detail="User-Token header invalid")
    # TODO: parse jwt token and verify
    return user_token