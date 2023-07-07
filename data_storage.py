import psycopg2.pool
import logging


class DBClient():
    """
    A class for interacting with an RDS database containing spot price data.
    """
       
    def __init__(self, host: str, name:str, user: str, passwd: str) -> None:
        """
        Initializes a new RDSRegionClient object with the given connection parameters.
        
        Args:
        - host (str): The hostname of the RDS instance.
        - port (int): The port number to use for the connection.
        - database (str): The name of the database to connect to.
        - user (str): The username to use for the connection.
        - passwd (str): The password to use for the connection.
        """
        logging.info(f"Connecting to {host} as {user}...")
        
        try:
            self.conn_pool = psycopg2.pool.SimpleConnectionPool(5, 34,
                user=user,
                password=passwd,
                host=host,
                dbname=name,
            )
            logging.info(f"Connected to database")
            
        except (psycopg2.Error, Exception) as e:
            logging.error(f"Error connecting to database: {e}")
            exit(1)
        
    
    def __del__(self) -> None:
        """
        Closes all connections in the connection pool when the object is deleted.
        """
        self.conn_pool.closeall()
        logging.info("Closed all connections")
    
    
    def insert_spot_array(self, spot_array: list) -> int:
        """
        Inserts a list of spot price data into the database.
        
        Args:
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
        insert_query = "INSERT INTO spot_prices (region, availability_zone, instance_type, product_description, spot_price, timestamp, retreival_timestamp) VALUES (%s, %s, %s, %s, %s, %s, %s)"
        
        conn = None
        try:
            conn = self.conn_pool.getconn()
            cursor = conn.cursor()
            
            cursor.executemany(insert_query, spot_array)
            conn.commit()
            total_rows = cursor.rowcount
            logging.info(f"Inserted {total_rows} rows")            
            
            return total_rows
            
        except (psycopg2.Error, Exception) as e:
            logging.error(f"Error inserting data: {e}")
            return -1
            
        finally:
            if conn is not None:     
               self.conn_pool.putconn(conn)
               logging.info(f"Returned connection to pool")

