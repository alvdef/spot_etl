import datetime
import psycopg2.pool
import os

class PostgresClient():
    """
    A class for interacting with postgresql containing spot price data.
    """
       
    def __init__(self, rds_host: str, user_name: str, password: str, db_name: str, logger) -> None:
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
        
        self.params = {
            "user": user_name,
            "password": password,
            "host": rds_host,
            "dbname": db_name,
        }
        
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
        
    
    def get_it_pd_tuples(self, region: str, availability_zone: str, start_time: datetime, end_time: datetime) -> bool:
        """
        Retrieves tuples of IT and PD data from the database for a given region, availability zone, and time range.
        
        Args:
            region (str): The name of the region to retrieve data for.
            availability_zone (str): The name of the availability zone to retrieve data for.
            start_time (datetime): The start time of the time range to retrieve data for.
            end_time (datetime): The end time of the time range to retrieve data for.
            
        Returns:
            - List[Tuple]: A list of tuples containing the retrieved data. Each tuple contains the following fields:
                - instance_type (str): The type of EC2 instance for which the spot price was observed.
                - product_description (str): A description of the product (operating system) associated with the spot price.
        """
        conn = None
        try:
            conn = self.conn_pool.getconn()
            cursor = conn.cursor()
            
            check_file = os.path.join(os.path.dirname(__file__), "sql/check_data_integrity.sql")
            cursor.execute(open(check_file, "r").read(), (region, availability_zone, start_time, end_time))
            
            return cursor.fetchall()
                                   
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error retreiving data: {e}", exc_info=True)
            exit(1)
            
        finally:
            if conn:
                self.conn_pool.putconn(conn)
                self.log.debug("Returned connection to pool")
           
    
    def insert_spot_array(self, region, spot_array: list) -> int:
        """
        Inserts a list of spot price data into the database.
        
        Parameters:
        - spot_array (list): A list of tuples, where each tuple contains the following elements:
            - region (str): The AWS region where the spot price was observed.
            - availability_zone (str): The availability zone where the spot price was observed.
            - instance_type (str): The type of EC2 instance for which the spot price was observed.
            - product_description (str): A description of the product associated with the spot price.
            - spot_price (float): The spot price observed.
            - timestamp (datetime): The timestamp when the spot price was observed.
            - retrieval_timestamp (datetime): The timestamp when the spot price data was retrieved.
        
        Returns:
        - bool: True if the data was successfully inserted, False otherwise.
        """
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
            return -1
            
        finally:
            if conn is not None:     
               self.conn_pool.putconn(conn)
               self.log.info(f"Returned connection to pool for region \"{region}\"")
               
    def check_table_exists(self, region: str) -> bool:
        """
        Checks if a table exists for the given region.
        
        Parameters:
            region (str): The name of the region to check for.
        
        Returns:
            bool: True if the table exists, False otherwise.
        """
        conn = None
        try:
            conn = self.conn_pool.getconn()
            cursor = conn.cursor()
            
            cursor.execute("SELECT EXISTS(SELECT * FROM information_schema.tables WHERE table_name=%s)", (region,))
            result = cursor.fetchone()[0]
            
            return result
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error checking if table exists: {e}", exc_info=True)
            exit(1)
            
        finally:
            if conn:
                self.conn_pool.putconn(conn)