from typing import List, Optional, Tuple
import psycopg2.pool

from packages.utils import EmptyLogger
from .database_manager import Psycopg2DatabaseManager
from ..interfaces import AbstractAppStorage


class SyncAppStorage(AbstractAppStorage):
    def __init__(self, logger=EmptyLogger()) -> None:
        """
        Initializes a new postgres connection object with the given connection parameters.

        Parameters:
        - logger: An instance of a logger object to use for logging.
        """
        self.log = logger

    ########################### TASK ###########################
    def new_task(self, user_id: str, task: str, ip: str) -> Optional[str]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = (
                f"INSERT INTO task_logs (user_id, task_type, task_status, ip, exec_start)"
                f"VALUES ('{user_id}', '{task}'::task_type, 'running'::task_status, '{ip}', NOW() AT TIME ZONE 'UTC') RETURNING id;"
            )

            cursor.execute(query)
            task_id = cursor.fetchone()[0]
            cursor.close()

            connection.commit()
            return task_id

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in new_task: {e}")
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_task_status(self, user_id: str, task_id: str) -> Optional[Tuple]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = (
                f"SELECT * FROM task_logs WHERE user_id='{user_id}' AND id='{task_id}'"
            )

            cursor.execute(query)
            task = cursor.fetchone()
            cursor.close()
            self.log.info(task)

            return task

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_task: {e}")
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def update_task_status(self, user_id: str, task_id: str, status: str) -> None:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = (
                f"UPDATE task_logs SET status='{status}'::task_status exec_finish = NOW() AT TIME ZONE 'UTC'"
                f" WHERE user_id='{user_id}' AND id='{task_id}'"
            )

            cursor.execute(query)
            cursor.close()
            connection.commit()

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in update_task_status: {e}")
            connection.rollback()
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    ########################### USER ###########################
    def create_user(
        self, email: str, roles: Optional[List[str]] = None
    ) -> Optional[Tuple]:
        roles = ["data"] if roles is None else roles
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = f"INSERT INTO users (email, roles) VALUES ('{email}', ARRAY[{roles}]::role_type[]);"
            cursor.execute(query)
            user = cursor.fetchone()

            connection.commit()
            cursor.close()
            return user

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in create_user: {e}")
            connection.rollback()
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def update_user(self, email: str, roles: List[str]) -> Optional[Tuple]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = f"UPDATE users SET roles=ARRAY[{roles}]::role_type[] WHERE email='{email}'"
            cursor.execute(query)
            user = cursor.fetchone()

            connection.commit()
            cursor.close()
            return user

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in update_user: {e}")
            connection.rollback()
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_user(self, email: str):
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()
        try:
            query = f"SELECT * FROM users WHERE email='{email}'"

            cursor.execute(query)
            user = cursor.fetchone()
            cursor.close()

            if user is None:
                return None

            user = {
                "id": user[0],
                "email": user[1],
                "roles": parse_pg_array(user[2]),
                "active": user[3],
            }
            if not user["active"]:
                return False
            else:
                return user

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_user: {e}")
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_user_by_id(self, id: str):
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = f"SELECT * FROM users WHERE id='{id}'"

            cursor.execute(query)
            user = cursor.fetchone()
            cursor.close()

            if user is None:
                return None

            user = {
                "id": user[0],
                "email": user[1],
                "roles": parse_pg_array(user[2]),
                "active": user[3],
            }
            self.log.info(user)
            if not user["active"]:
                return False
            else:
                return user

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_user: {e}")
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_role(self, email: str):
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = f"SELECT roles FROM users WHERE email='{email}'"

            cursor.execute(query)
            role = cursor.fetchone()
            cursor.close()

            return role

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_role: {e}")
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)


def parse_pg_array(array_str):
    # Remove the outer curly braces and split the string into a list at the commas
    return array_str.strip("{}").split(",")
