import asyncio

from packages.database import AsyncpgDatabaseManager, AsyncAppStorage


async def main():
    await AsyncpgDatabaseManager.initialize()
    pg = AsyncAppStorage()

    user = await pg.create_user("alvaro.defrancisco03@gmail.com", ["data", "task"])
    print(user)


asyncio.run(main())
