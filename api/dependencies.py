import os
from dotenv import load_dotenv

from fastapi import HTTPException

async def verify_token(user_token: str):
    api_key = user_token.split('-')
    
    load_dotenv()
    if api_key[1] != str(os.getenv('API_PASSWORD')):
        raise HTTPException(status_code=400, detail="User-Token header invalid")

    return api_key[0]