import os
import psycopg2.pool
from dotenv import load_dotenv

from ..interfaces import AbstractDatabaseManager

MIN_CONNECTIONS = 5
MAX_CONNECTIONS = 35


class Psycopg2DatabaseManager(AbstractDatabaseManager):
    _pool = None
    _pooled = None

    @classmethod
    def initialize(cls, pool=True):
        cls._pooled = pool
        try:
            # Access environment variables
            load_dotenv()
            cls._db_params = {
                "host": str(os.getenv("DB_HOST")),
                "user": str(os.getenv("DB_USER")),
                "password": str(os.getenv("DB_PASSWORD")),
                "database": str(os.getenv("DB_NAME")),
                "port": str(os.getenv("DB_PORT")) if os.getenv("DB_PORT") else 5432,
            }
        except Exception as e:
            print(f"Error loading enviroment variables: {e}")
            raise e
        if pool:
            try:
                cls._pool = psycopg2.pool.ThreadedConnectionPool(
                    MIN_CONNECTIONS,
                    MAX_CONNECTIONS,
                    connect_timeout=10,
                    **cls._db_params,
                )
                print(f"DatabaseManager initialized. {cls._pool}")
            except psycopg2.OperationalError as e:
                print(f"Operational error: {e}")
                raise e
            except Exception as e:
                print(f"Error creating pool: {e}")
                raise e
        # cls.setup_model()

    @classmethod
    def setup_model(cls):
        connection = cls.get_connection()
        cursor = connection.cursor()

        try:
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
                cursor.execute(open(file, "r").read())
            connection.commit()

        except Exception as e:
            print(f"Error in setup_model: {e}")
            raise e

        finally:
            cursor.close()
            cls.release_connection(connection)

    @classmethod
    def release_connection(cls, connection: psycopg2.extensions.connection):
        if cls._pooled:
            if not isinstance(cls._pool, psycopg2.pool.ThreadedConnectionPool):
                raise Exception("DatabaseManager not initialized.")
            cls._pool.putconn(connection)
        else:
            connection.close()

    @classmethod
    def get_connection(cls) -> psycopg2.extensions.connection:
        if cls._pooled:
            if not isinstance(cls._pool, psycopg2.pool.ThreadedConnectionPool):
                raise Exception("DatabaseManager not initialized.")
            connection = cls._pool.getconn()
        else:
            connection = psycopg2.connect(**cls._db_params)
        return connection

    @classmethod
    def close(cls):
        if cls._pooled:
            if not isinstance(cls._pool, psycopg2.pool.ThreadedConnectionPool):
                raise Exception("DatabaseManager not initialized.")
            cls._pool.closeall()
