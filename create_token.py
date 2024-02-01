import asyncio
import logging
import os
from api.auth.jwt import create_token_response

from packages.database import AsyncpgDatabaseManager, AsyncAppStorage


async def main():
    await AsyncpgDatabaseManager.initialize()
    pg = AsyncAppStorage()

    user = await pg.get_user("alvaro.defrancisco03@gmail.com")
    print(user)

    print(create_token_response(user))


asyncio.run(main())
