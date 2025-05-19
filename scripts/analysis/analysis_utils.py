import pandas as pd
from database import SyncSpotStorage, Psycopg2DatabaseManager


def execute_query(query: str, params: tuple = ()) -> pd.DataFrame:
    """
    Execute a SQL query and return the result as a DataFrame. Initializes the
    database manager
    """
    try:
        Psycopg2DatabaseManager.initialize(pool=False)

        storage = SyncSpotStorage()
        data = storage._fetch_all_columns(query, params)
        return pd.DataFrame(data)
    except Exception as e:
        print(f"Failed to execute query: {e}")
        return pd.DataFrame()
    finally:
        Psycopg2DatabaseManager.close()
