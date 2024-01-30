import os
import psycopg2.pool
from dotenv import load_dotenv

from utils import get_logger
from packages.database.interfaces import AbstractDatabaseManager


class Psycopg2DatabaseManager(AbstractDatabaseManager):
    _pool = None
    logger = get_logger(__name__)

    @classmethod
    def initialize(cls):
        if cls._pool is not None:
            return
        try:
            # Access environment variables
            load_dotenv()
            host = str(os.getenv("DB_HOST"))
            user = str(os.getenv("DB_USER"))
            password = str(os.getenv("DB_PASSWORD"))
            dbname = str(os.getenv("DB_NAME"))
            port = str(os.getenv("DB_PORT")) if os.getenv("DB_PORT") else 5432
            cls._pool = psycopg2.pool.ThreadedConnectionPool(
                5, 35, host=host, user=user, password=password, dbname=dbname, port=port
            )
            cls.setup_model()
            cls.logger.debug(f"DatabaseManager initialized. {cls._pool}")

        except Exception as e:
            cls.logger.error(f"Error initializing database: {e}")
            raise e

    @classmethod
    def setup_model(cls):
        connection = cls.get_connection()
        cursor = connection.cursor()

        try:
            init_dir = os.path.join(
                os.path.dirname(os.path.dirname(__file__)), "sql/init"
            )

            # schema files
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
            cls.logger.error(f"Error in setup_model: {e}")
            raise e

        finally:
            cursor.close()
            cls.release_connection(connection)

    @classmethod
    def release_connection(cls, connection):
        if not isinstance(cls._pool, psycopg2.pool.ThreadedConnectionPool):
            raise Exception("DatabaseManager not initialized.")
        cls._pool.putconn(connection)
        cls.logger.debug(f"Connection released.")

    @classmethod
    def get_connection(cls):
        if not isinstance(cls._pool, psycopg2.pool.ThreadedConnectionPool):
            raise Exception("DatabaseManager not initialized.")
        connection = cls._pool.getconn()
        return connection

    @classmethod
    def close(cls):
        if not isinstance(cls._pool, psycopg2.pool.ThreadedConnectionPool):
            raise Exception("DatabaseManager not initialized.")
        cls._pool.closeall()
