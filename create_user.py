import asyncio

from packages.database.asyncr.database_manager import (
    AsyncpgDatabaseManager as DatabaseManager,
)
from packages.database.asyncr.app_storage import AsyncAppStorage as AppStorage


async def main():
    await DatabaseManager.initialize()
    pg = AppStorage()

    user = await pg.create_user("alvaro.defrancisco03@gmail.com", ["data", "task"])
    print(user)


asyncio.run(main())
