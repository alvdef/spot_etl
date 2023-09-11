from datetime import datetime
import psycopg2.pool
import os

from .storage import Storage
from ..empty_logger import empty_logger

class PostgresClient(Storage):
    """
    A class for interacting with postgresql containing spot price data.
    """
       
    def __init__(self, rds_host: str, user_name: str, password: str, db_name: str, logger = empty_logger) -> None:
        """
        Initializes a new postgres connection object with the given connection parameters.
        
        Parameters:
            rds_host (str): The hostname of the RDS instance.
            user_name (str): The username to use when connecting to the database.
            password (str): The password to use when connecting to the database.
            db_name (str): The name of the database to connect to.
            logger: An instance of a logger object to use for logging.
        """
        self.log = logger
        self.log.info(f"Connecting to {rds_host} as {user_name}...")
               
        try:
            self.conn_pool = psycopg2.pool.SimpleConnectionPool(5, 34,
                user=user_name,
                password=password,
                host=rds_host,
                dbname=db_name,
            )
            self.log.info(f"Connected to database")
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error connecting to database: {e}", exc_info=True)
            exit(1)
        
    
    def __del__(self) -> None:
        """
        Closes all connections in the connection pool when the object is deleted.
        """
        self.conn_pool.closeall()
        self.log.info("Closed all connections")
        
    
    def get_instance_os(self, region: str, start_time: datetime, end_time: datetime) -> 'list[tuple]':
        conn = None
        try:
            conn = self.conn_pool.getconn()
            cursor = conn.cursor()
            
            check_file = os.path.join(os.path.dirname(__file__), "sql/get_instance_os.sql")
            cursor.execute(open(check_file, "r").read(), (region, start_time, end_time))
            
            tuples = cursor.fetchall()
            self.log.info(f"Retrieved {len(tuples)} prices from local \t({start_time} -- {end_time}) \tregion: {region}")
            return tuples
                                   
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error retreiving data: {e}", exc_info=True)
            return None
            
        finally:
            if conn:
                self.conn_pool.putconn(conn)
                self.log.debug("Returned connection to pool")
           
    
    def insert_price_array(self, region: str, spot_array: list) -> int:
        conn = None
        try:
            conn = self.conn_pool.getconn()
            cursor = conn.cursor()
            
            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert_array.sql")
            schema_file = os.path.join(os.path.dirname(__file__), "sql/schema.sql")
            
            with open(schema_file, "r") as f:
                cursor.execute(f.read())
            
            cursor.executemany(open(insert_file, "r").read(), spot_array)
            
            conn.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} rows into the database for region \"{region}\"")
            
            return total_rows
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error inserting data: {e}", exc_info=True)
            return None
            
        finally:
            if conn is not None:     
               self.conn_pool.putconn(conn)
               self.log.debug(f"Returned connection to pool for region \"{region}\"")



    def get_prices(self, region: str = None, av_zone: str = None, instance_type: str = None, product_description: str = None, 
                   spot_price: float = None, price_timestamp: 'tuple[datetime, datetime]' = None, 
                   retrieval_timestamp: 'tuple[datetime, datetime]' = None) -> 'list[tuple]':
        conn = None
        try:
            conn = self.conn_pool.getconn()
            cursor = conn.cursor()
            
            query = "SELECT * FROM spot_prices WHERE 1=1"  # Start with a valid SQL query.

            # Check each parameter and add corresponding conditions to the query.
            if region:
                query += f" AND region = '{region}'"
            if av_zone:
                query += f" AND av_zone = '{av_zone}'"
            if instance_type:
                query += f" AND instance_type = '{instance_type}'"
            if product_description:
                query += f" AND product_description = '{product_description}'"
            if spot_price is not None:
                query += f" AND spot_price = {spot_price}"
            if price_timestamp:
                start_time, end_time = price_timestamp
                query += f" AND price_timestamp >= '{start_time}' AND price_timestamp < '{end_time}'"
            if retrieval_timestamp:
                start_time, end_time = retrieval_timestamp
                query += f" AND retrieval_timestamp >= '{start_time}' AND retrieval_timestamp < '{end_time}'"

            cursor.execute(query)
            results = cursor.fetchall()
            
            return results
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error retrieving data: {e}", exc_info=True)
            return None
                
        finally:
            if conn is not None:     
                self.conn_pool.putconn(conn)
                self.log.debug(f"Returned connection to pool for region \"{region}\"")


      
    def check_table_exists(self, table: str) -> bool:
        """
        Checks if a table exists for the given region.
        
        Parameters:
            table (str): The name of the table to check for.
        
        Returns:
            bool: True if the table exists, False otherwise. None if an error occurred.
        """
        conn = None
        try:
            conn = self.conn_pool.getconn()
            cursor = conn.cursor()
            
            cursor.execute("SELECT EXISTS(SELECT * FROM information_schema.tables WHERE table_name=%s)", (table,))
            result = cursor.fetchone()[0]
            
            return result
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error checking if table exists: {e}", exc_info=True)
            return None
            
        finally:
            if conn:
                self.conn_pool.putconn(conn)