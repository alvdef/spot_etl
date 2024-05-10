from typing import Dict, List, Optional, Tuple
from database import AsyncpgDatabaseManager, AbstractAppStorage


class AsyncStorageError(Exception):
    pass


class AsyncAppStorage(AbstractAppStorage):
    # TASK
    async def new_task(
        self, user_id: str, task: str, ip: str, task_id: Optional[str] = None
    ) -> Optional[str]:
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            async with connection.transaction():
                if task_id:
                    query = """
                        INSERT INTO task_logs (id, user_id, task_type, task_status, ip, exec_start)
                        VALUES ($4, $1, $2::task_type, 'running'::task_status, $3, NOW() AT TIME ZONE 'UTC') RETURNING id;
                    """
                    task_id_ret = await connection.fetchval(query, user_id, task, ip)
                else:
                    query = """
                        INSERT INTO task_logs (id, user_id, task_type, task_status, ip, exec_start)
                        VALUES ($1, $2, $3::task_type, 'running'::task_status, $4, NOW() AT TIME ZONE 'UTC') RETURNING id;
                    """
                    task_id_ret = await connection.fetchval(
                        query, task_id, user_id, task, ip
                    )

                return task_id_ret

        except Exception as e:
            print(f"Error in new_task: {e}")
            raise AsyncStorageError
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_task_status(self, user_id: str, task_id: str) -> Optional[Tuple]:
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            async with connection.transaction():
                query = """
                    SELECT * FROM task_logs WHERE user_id=$1 AND id=$2;
                """
                task = await connection.fetchrow(query, user_id, task_id)
                return task

        except Exception as e:
            print(f"Error in get_task: {e}")
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def update_task_status(self, user_id: str, task_id: str, status: str) -> None:
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            async with connection.transaction():
                query = """
                    UPDATE task_logs SET status=$1::task_status, exec_finish = NOW() AT TIME ZONE 'UTC'
                    WHERE user_id=$2 AND id=$3"
                """
                await connection.execute(query, status, user_id, task_id)

        except Exception as e:
            print(f"Error in update_task_status: {e}")
            raise AsyncStorageError
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    # USER
    async def create_user(
        self, email: str, password: str, roles: Optional[List[str]] = None
    ) -> Optional[Dict]:
        roles = ["data"] if roles is None else roles
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            async with connection.transaction():
                query = """
                    INSERT INTO users (email, password, roles)
                    VALUES ($1, $2, $3::role_type[])
                    RETURNING *;
                """
                user = await connection.fetchrow(query, email, password, roles)
                return user

        except Exception as e:
            print(f"Error in create_user: {e}")
            raise AsyncStorageError
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def update_user_role(
        self, email: str, roles: Optional[List[str]]
    ) -> Optional[Dict]:
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            async with connection.transaction():
                query = """
                    UPDATE users
                    SET roles=$1::role_type[]
                    WHERE email=$2
                    RETURNING *;
                """
                user = await connection.fetchrow(query, roles, email)
                return user

        except Exception as e:
            print(f"Error in update_user_role: {e}")
            raise AsyncStorageError
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def activate_user(self, email: str) -> Optional[Dict]:
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            async with connection.transaction():
                query = """
                    UPDATE users
                    SET active=true
                    WHERE email=$1
                    RETURNING *;
                """
                user = await connection.fetchrow(query, email)
                return user

        except Exception as e:
            print(f"Error in activate_user: {e}")
            raise AsyncStorageError
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_user(self, email: str) -> Optional[Dict]:
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            async with connection.transaction():
                query = """
                    SELECT * FROM users
                    WHERE email=$1 AND active=true;
                """
                user = await connection.fetchrow(query, email)
                return user

        except Exception as e:
            print(f"Error in get_user: {e}")
            raise AsyncStorageError
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_user_by_id(self, user_id: str) -> Optional[Dict]:
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            async with connection.transaction():
                query = """
                    SELECT * FROM users
                    WHERE id=$1 AND active=true;
                """
                user = await connection.fetchrow(query, user_id)
                return user

        except Exception as e:
            print(f"Error in get_user_by_id: {e}")
            raise AsyncStorageError
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_role(self, email: str) -> Optional[List[str]]:
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            async with connection.transaction():
                query = """
                    SELECT roles FROM users
                    WHERE email=$1;
                """
                role = await connection.fetchval(query, email)
                return role or []

        except Exception as e:
            print(f"Error in get_role: {e}")
            raise AsyncStorageError
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)
