import asyncio
import os
from dotenv import load_dotenv
import asyncpg

from ..interfaces import AbstractDatabaseManager
from log import get_logger

TIMEOUT_CLOSE = 2


class AsyncpgDatabaseManager(AbstractDatabaseManager):
    logger = get_logger()
    _pool = None
    _pooled = None

    @classmethod
    async def initialize(cls, pool=True):
        cls._pooled = pool
        try:
            load_dotenv()
            cls._db_params = {
                "host": str(os.getenv("DB_HOST")),
                "user": str(os.getenv("DB_USER")),
                "password": str(os.getenv("DB_PASSWORD")),
                "database": str(os.getenv("DB_NAME")),
                "port": str(os.getenv("DB_PORT")) if os.getenv("DB_PORT") else 5432,
            }
        except Exception as e:
            cls.logger.error(f"Error loading environment variables: {e}")
            raise e

        if pool:
            try:
                cls._pool = await asyncpg.create_pool(**cls._db_params, min_size=2, max_size=6)
                cls.logger.info(f"DatabaseManager initialized. {cls._pool}")

            except ConnectionRefusedError as e:
                cls.logger.error(f"Connection refused.")
                raise e
            except Exception as e:
                cls.logger.error(f"Error creating pool: {e}")
                raise e
        # await cls.setup_model()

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
        if cls._pooled:
            cls.logger.info(f"Getting connection from pool: {cls._pool}")
            if not isinstance(cls._pool, asyncpg.pool.Pool):
                raise Exception("DatabaseManager not initialized.")
            conn = await cls._pool.acquire()
        else:
            cls.logger.info(f"Getting connection: {cls._db_params}")
            conn = await asyncpg.connect(**cls._db_params)
        return conn

    @classmethod
    async def release_connection(cls, connection: asyncpg.connection.Connection):
        if cls._pooled:
            cls.logger.info(f"Releasing connection: {connection}")
            if not isinstance(cls._pool, asyncpg.pool.Pool):
                raise Exception("DatabaseManager not initialized.")
            await cls._pool.release(connection)
        
        else:
            cls.logger.info(f"Closing connection: {connection}")
            await connection.close()                    

    @classmethod
    async def close(cls):
        if cls._pooled:        
            if not isinstance(cls._pool, asyncpg.pool.Pool):
                raise Exception("DatabaseManager not initialized.")
            try:
                await asyncio.wait_for(cls._pool.close(), TIMEOUT_CLOSE)
                cls.logger.info(f"DatabaseManager closed.")
            except asyncio.TimeoutError:
                cls.logger.error(f"Timeout closing DatabaseManager.")

    @staticmethod
    async def read_sql_file(file_path) -> str:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        with open(file_path, "r") as file:
            return file.read()
