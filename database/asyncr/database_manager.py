import asyncio
import os
from typing import Union
from dotenv import load_dotenv
import asyncpg
from sshtunnel import SSHTunnelForwarder

from ..interfaces import AbstractDatabaseManager

TIMEOUT_CLOSE = 2


class AsyncpgDatabaseManager(AbstractDatabaseManager):
    _pool = None
    _pooled = None
    _tunnel = None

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
            cls._ssh_params = (
                {
                    "ssh_address_or_host": os.getenv("SSH_HOST"),
                    "ssh_username": os.getenv("SSH_USER"),
                    "ssh_private_key": os.getenv("SSH_PRIVATE_KEY_PATH"),
                    "remote_bind_address": (
                        cls._db_params["host"],
                        cls._db_params["port"],
                    ),
                }
                if os.getenv("SSH_HOST")
                else None
            )

        except Exception as e:
            print(f"Error loading environment variables: {e}")
            raise e

        if cls._ssh_params:
            try:
                cls._tunnel = SSHTunnelForwarder(**cls._ssh_params)
                cls._tunnel.start()
                cls._db_params["host"] = cls._tunnel.local_bind_host
                cls._db_params["port"] = cls._tunnel.local_bind_port

            except Exception as e:
                print(f"Error starting SSH tunnel: {e}")
                raise e

        if pool:
            try:
                cls._pool = await asyncpg.create_pool(
                    **cls._db_params,
                    min_size=2,
                    max_size=6,
                    connection_class=asyncpg.Connection,
                )
                print(f"DatabaseManager initialized. {cls._pool}")
                # await cls.setup_model()

            except ConnectionRefusedError as e:
                print("Connection refused.")
                raise e
            except Exception as e:
                print(f"Error creating pool: {e}")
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

        print("Database setup complete.")

    @classmethod
    async def get_connection(
        cls,
    ) -> Union[asyncpg.connection.Connection, asyncpg.pool.PoolConnectionProxy]:
        if cls._pooled:
            if not isinstance(cls._pool, asyncpg.pool.Pool):
                raise Exception("DatabaseManager not initialized.")
            conn = await cls._pool._acquire(20)
        else:
            print(f"Getting connection: {cls._db_params}")
            conn = await asyncpg.connect(**cls._db_params)
        return conn

    @classmethod
    async def release_connection(
        cls,
        connection: Union[
            asyncpg.connection.Connection, asyncpg.pool.PoolConnectionProxy
        ],
    ):
        if cls._pooled:
            if not isinstance(cls._pool, asyncpg.pool.Pool):
                raise Exception("DatabaseManager not initialized.")
            await cls._pool.release(connection)

        else:
            print(f"Closing connection: {connection}")
            await connection.close()

    @classmethod
    async def close(cls):
        if cls._pooled:
            if not isinstance(cls._pool, asyncpg.pool.Pool):
                raise Exception("DatabaseManager not initialized.")
            try:
                await asyncio.wait_for(cls._pool.close(), TIMEOUT_CLOSE)
                print("DatabaseManager closed.")
            except asyncio.TimeoutError:
                print("Timeout closing DatabaseManager.")

    @staticmethod
    async def read_sql_file(file_path) -> str:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        with open(file_path, "r") as file:
            return file.read()
