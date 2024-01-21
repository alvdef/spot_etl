import asyncio
import os
from dotenv import load_dotenv
import asyncpg

from utils import get_logger
from packages.database.interfaces import AbstractDatabaseManager


class AsyncpgDatabaseManager(AbstractDatabaseManager):
    logger = get_logger(__name__)
    _pool = None

    @classmethod
    async def initialize(cls):
        try:
            load_dotenv()
            host = str(os.getenv("DB_HOST"))
            user = str(os.getenv("DB_USER"))
            password = str(os.getenv("DB_PASSWORD"))
            dbname = str(os.getenv("DB_NAME"))
            port = str(os.getenv("DB_PORT")) if os.getenv("DB_PORT") else 5432

            db_params = {
                "host": host,
                "user": user,
                "password": password,
                "database": dbname,
                "port": port,
            }

            cls._pool = await asyncpg.create_pool(**db_params, min_size=2, max_size=6)
            await cls.setup_model()
            cls.logger.info(f"DatabaseManager initialized. {cls._pool}")

        except Exception as e:
            cls.logger.error(f"Error initializing async database: {e}")
            raise e

    @classmethod
    async def setup_model(cls):
        connection = await cls.get_connection()
        async with connection.transaction():
            init_dir = os.path.join(
                os.path.dirname(os.path.dirname(__file__)), "sql/init"
            )

            schema_files = [
                os.path.join(init_dir, f)
                for f in os.listdir(init_dir)
                if os.path.isfile(os.path.join(init_dir, f))
            ]
            schema_files.sort()

            for file in schema_files:
                sql = await cls.read_sql_file(file)
                await connection.execute(sql)

        cls.logger.info("Database setup complete.")

    @classmethod
    async def get_connection(cls) -> asyncpg.connection.Connection:
        cls.logger.info(f"Getting connection from pool: {cls._pool}")
        return await cls._pool.acquire()

    @classmethod
    async def release_connection(cls, connection: asyncpg.connection.Connection):
        cls.logger.info(f"Releasing connection: {connection}")
        await cls._pool.release(connection)

    @classmethod
    async def close(cls):
        timeout = 2
        try:
            await asyncio.wait_for(cls._pool.close(), timeout)
            cls.logger.info(f"DatabaseManager closed.")
        except asyncio.TimeoutError:
            cls.logger.error(f"Timeout closing DatabaseManager.")

    @staticmethod
    async def read_sql_file(file_path) -> str:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        with open(file_path, "r") as file:
            return file.read()


# class AsyncPgDatabaseManager(DatabaseManager):
#     _pool = None
#     logger = get_logger(__name__)

#     @classmethod
#     async def initialize(cls):
#         if cls._pool is not None:
#             return
#         try:
#             # Access environment variables
#             load_dotenv()
#             host = str(os.getenv('DB_HOST'))
#             user = str(os.getenv('DB_USER'))
#             password = str(os.getenv('DB_PASSWORD'))
#             dbname = str(os.getenv('DB_NAME'))
#             port = str(os.getenv('DB_PORT')) if os.getenv('DB_PORT') else 5432

#             cls._pool = await asyncpg.create_pool(
#                 host=host,
#                 user=user,
#                 password=password,
#                 database=dbname,
#                 port=port,
#                 min_size=5,
#                 max_size=35
#             )
#             await cls.setup_model()
#             cls.logger.info(f"DatabaseManager initialized. {cls._pool}")

#             yield
#             cls._pool.close()

#         except Exception as e:
#             cls.logger.error(f"Error initializing database: {e}")
#             raise e

#     @classmethod
#     async def setup_model(cls):
#         async with cls._pool.acquire() as connection:
#             async with connection.transaction():
#                 init_dir = os.path.join(os.path.dirname(__file__), "sql/init")

#                 # schema files
#                 schema_files = [os.path.join(init_dir, f) for f in os.listdir(init_dir) if
#                                 os.path.isfile(os.path.join(init_dir, f))]
#                 schema_files.sort()

#                 for file in schema_files:
#                     sql = await cls.read_sql_file(file)
#                     await connection.execute(sql)

#         cls.logger.info("Database setup complete.")

#     @classmethod
#     async def release_connection(cls, connection):
#         await cls._pool.release(connection)
#         cls.logger.info(f"Connection released.")

#     @classmethod
#     async def get_connection(cls):
#         connection = await cls._pool.acquire()
#         return connection

#     @staticmethod
#     async def read_sql_file(file_path):
#         if not os.path.exists(file_path):
#             raise FileNotFoundError(f"File not found: {file_path}")

#         with open(file_path, "r") as file:
#             return file.read()
