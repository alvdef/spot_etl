from datetime import datetime, timedelta
import psycopg2.pool
import os
from dotenv import load_dotenv
import pytz

from .storage import Storage
from ..empty_logger import empty_logger

class PostgresClient(Storage):
    """
    A class for interacting with postgresql containing spot price data.
    """
       
    def __init__(self, logger = empty_logger.EmptyLogger()) -> None:
        """
        Initializes a new postgres connection object with the given connection parameters.
        
        Parameters:
        - logger: An instance of a logger object to use for logging.
        """
        self.log = logger
        self.conn = None
        try: 
            # self.conn = DatabaseManager.get_connection(host, user, password, dbname)
            self.conn = DatabaseManager.get_connection()
            # self.log.info(f"Got pool connection")
        except:
            self.log.error(f"Error getting pool connection from the database")
            self.conn = None
        
        
    def __del__(self):
        DatabaseManager.release_connection(self.conn)
        

    def get_spot_prices(self, region: str = None, av_zone: str = None, instance_type: str = None, product_description: str = None, 
                   spot_price: float = None, price_timestamp: 'tuple[datetime, datetime]' = None, 
                   retrieval_timestamp: 'tuple[datetime, datetime]' = None) -> 'list[tuple]':
        try:
            cursor = self.conn.cursor()
            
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
                if start_time:
                    query += f" AND price_timestamp >= '{start_time}' AT TIME ZONE 'UTC'"
                if end_time:
                    query += f" AND price_timestamp < '{end_time}' AT TIME ZONE 'UTC'"
                if not start_time and end_time:
                    raise Exception("price_timestamp end provided without start")
            if retrieval_timestamp:
                start_time, end_time = retrieval_timestamp
                if start_time:
                    query += f" AND retrieval_timestamp >= '{start_time}' AT TIME ZONE 'UTC'"
                if end_time:
                    query += f" AND retrieval_timestamp < '{end_time}' AT TIME ZONE 'UTC'"
                if not start_time and end_time:
                    raise Exception("retrieval_timestamp end provided without start")

            cursor.execute(query)
            results = cursor.fetchall()
            
            cursor.close()
            return results
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error retrieving data: {e}")
            return []
    
    def get_on_demand_prices(self, region: str = None, instance_type: str = None, product_description: str = None, 
                   on_demand_price: float = None) -> 'list[tuple]':
        try:
            cursor = self.conn.cursor()
            
            query = "SELECT * FROM on_demand_prices WHERE 1=1"  # Start with a valid SQL query.
            # Check each parameter and add corresponding conditions to the query.
            if region:
                query += f" AND region = '{region}'"
            if instance_type:
                query += f" AND instance_type = '{instance_type}'"
            if product_description:
                query += f" AND product_description = '{product_description}'"
            if on_demand_price is not None:
                query += f" AND on_demand_price = {on_demand_price}"

            cursor.execute(query)
            results = cursor.fetchall()
            
            cursor.close()
            return results
        
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error retrieving data: {e}")
            return []
    
    def get_regions_av_zones(self) -> 'tuple[list, list]':
        try:
            cursor = self.conn.cursor()
            
            spot_query = "SELECT DISTINCT region, av_zone FROM spot_prices"
            on_demand_query = "SELECT DISTINCT region FROM on_demand_prices"
            
            cursor.execute(spot_query)
            spot_results = cursor.fetchall()

            cursor.execute(on_demand_query)
            on_demand_results = cursor.fetchall()
            
            cursor.close()
            return spot_results, on_demand_results
        
        except:
            self.log.error(f"Error retrieving regions and availability zones")
            return []


    def get_spot_price_curation(self, start: datetime) -> 'tuple[list, list]':
        # retieval es una hora menos que start (el ultimo retrieval que se hizo)
        # start y end son las horas para las que buscamos nuevos precios
        retrieval_timestamp = start - timedelta(hours=1)
        end = start + timedelta(hours=1)
        try:
            cursor = self.conn.cursor()
            query_last_prices = f"SELECT id, region, av_zone, instance_type, product_description" \
                f" FROM raw_spot_prices WHERE price_timestamp >= '{start}' AT TIME ZONE 'UTC' AND price_timestamp < '{end}' AT TIME ZONE 'UTC'"
                
            query_previous_prices = f"SELECT id, region, av_zone, instance_type, product_description" \
                f" FROM spot_prices WHERE retrieval_timestamp = '{retrieval_timestamp}' AT TIME ZONE 'UTC'"

            cursor.execute(query_last_prices)
            last_prices = cursor.fetchall()  # Fetch the raw spot prices data

            cursor.execute(query_previous_prices)
            previous_prices = cursor.fetchall()  # Fetch the price retrieval data

            cursor.close()
            return last_prices, previous_prices

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_spot_prices_curation: {e}")
            return [], []
        
    def get_missing_prices(self, spot: bool, start: datetime, end: datetime, region: str = None):
        try:
            cursor = self.conn.cursor()
            query = f"SELECT region, av_zone, instance_type, product_description, retrieval_timestamp " \
                    f"FROM missing_prices " \
                    f"WHERE spot='{spot}' AND retrieval_timestamp >= '{start}' AT TIME ZONE 'UTC' AND retrieval_timestamp < '{end}' AT TIME ZONE 'UTC'"
            if region:
                query += f" AND region = '{region}'"    
            
            cursor.execute(query)
            missing_prices = cursor.fetchall()  # Fetch the raw spot prices data
            missing_prices = [list(price[:4]) + [price[4].replace(tzinfo=pytz.utc)] for price in missing_prices]

            cursor.close()
            return missing_prices

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_spot_prices_curation: {e}")
            return []
        
    def get_non_existent_prices(self, spot: bool, region: str=None):
        try:
            cursor = self.conn.cursor()
            query = f"SELECT region, av_zone, instance_type, product_description " \
                    f"FROM non_existent_prices WHERE spot = '{spot}'"
            if region:
                query += f" AND region = '{region}'"
            
            cursor.execute(query)
            non_existent_prices = cursor.fetchall()  # Fetch the raw spot prices data

            cursor.close()
            return non_existent_prices

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_non_existent_prices: {e}")
            return []
        
    def insert_non_existent_prices(self, region: str, prices: 'list[tuple]', spot: bool):
        try:
            cursor = self.conn.cursor()
            
            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/non_existent_price.sql")
            cursor.executemany(open(insert_file, "r").read(), [(spot,) + price for price in prices])
            
            self.conn.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} non existent prices for region \"{region}\"")
            
            cursor.close()
            return total_rows
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_non_existent_prices: {e}")
            return 0
    

    def insert_on_demand_prices(self, prices: 'list[tuple]') -> int:
        try:
            cursor = self.conn.cursor()
            
            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/on_demand_price.sql")
            cursor.executemany(open(insert_file, "r").read(), prices)
            
            self.conn.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} on_demand prices into the database")
            
            cursor.close()
            return total_rows
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_on_demand_prices: {e}")
            return 0
    
    def insert_curated_ids(self, ids: 'list[int]', timestamp: datetime) -> int:
        try:
            cursor = self.conn.cursor()
        
            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/curated_price_id.sql")
            cursor.executemany(open(insert_file, "r").read(), [(id, timestamp) for id in ids])
            
            self.conn.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} completed prices into the database for timestamp \"{timestamp}\"")
            
            cursor.close()
            return total_rows
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_curated_ids: {e}")
            return 0


    def insert_missing_spot_prices(self, region: str, prices: 'list[tuple]') -> int:
        # (region, availability_zone[-1], instance_type, product_description, retreival_timestamp)
        try:
            cursor = self.conn.cursor()
            
            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/missing_spot_prices.sql")
            
            cursor.executemany(open(insert_file, "r").read(), prices)
            
            self.conn.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Registered {total_rows} missing tuples into the database for region \"{region}\"")
            
            cursor.close()
            return total_rows
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_missing_spot_prices: {e}")
            return 0


    def insert_spot_prices(self, region: str, spot_array: 'list[tuple]') -> int:
        try:
            cursor = self.conn.cursor()
            
            if len(spot_array[0]) == 6:
                insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/raw_spot_price.sql")            
            elif len(spot_array[0] == 7):
                insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/complete_spot_price.sql")
            else:
                raise Exception("Invalid number of elements in spot price tuple")
            
            cursor.executemany(open(insert_file, "r").read(), spot_array)
            
            self.conn.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} rows into the database for region \"{region}\"")
            
            cursor.close()
            return total_rows
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_spot_prices: {e}")
            return 0
            
              
    def insert_price_stats(self, stats: 'list[tuple]') -> int:
        try:
            cursor = self.conn.cursor()
            
            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/price_stats.sql")      
            cursor.executemany(open(insert_file, "r").read(), stats)
            
            self.conn.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} stats.")
            
            cursor.close()
            return total_rows
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_price_stats: {e}")
            return 0

    def insert_price_frequency(self, stats: 'list[tuple]') -> int:
        try:
            cursor = self.conn.cursor()
            
            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/price_frequency.sql")      
            cursor.executemany(open(insert_file, "r").read(), stats)
            
            self.conn.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} stats.")
            
            cursor.close()
            return total_rows
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_price_stats: {e}")
            return 0


    def insert_retrieval_log(self, log: dict, start_time: datetime, end_time: datetime) -> None:
        try:
            cursor = self.conn.cursor()

            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/log_retrieval.sql")
            cursor.execute(open(insert_file, "r").read(), (
                log['region'],
                log['num_prices'],
                log['num_az'],
                log['num_it'],
                start_time,
                end_time
            ))
            
            self.conn.commit()
            cursor.close()

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_retrieval_log: {e}")
    
    
    def insert_missing_spot_prices_log(self, region: str, stats: dict, start_time: datetime, end_time: datetime) -> None:
        try:
            cursor = self.conn.cursor()
            
            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/log_control.sql")
            cursor.execute(open(insert_file, "r").read(), (
                region,
                stats['total'],
                stats['missing'],
                stats['prop_missing'],
                start_time,
                end_time
            ))

            self.conn.commit()
            cursor.close()
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_missing_spot_prices_log: {e}")
            
        
class DatabaseManager:
    _pool = None

    @classmethod
    def get_connection(cls):
        if cls._pool is None:
            # Access environment variables
            load_dotenv()
            host = str(os.getenv('DB_HOST'))
            user = str(os.getenv('DB_USER'))
            password = str(os.getenv('DB_PASSWORD'))
            dbname = str(os.getenv('DB_NAME'))
            cls._pool = psycopg2.pool.SimpleConnectionPool(5, 35, 
                host=host, 
                user=user, 
                password=password, 
                dbname=dbname
            )

            cls.init_db()
            
        conn = cls._pool.getconn()
        return conn

    @classmethod
    def init_db(cls):
        try:
            conn = cls.get_connection()
            cursor = conn.cursor()
            
            init_dir = os.path.join(os.path.dirname(__file__), "sql/init")
            # initialize database
            init_file = os.path.join(init_dir, "init.sql")
            if init_file:
                cursor.execute(open(init_file, "r").read())
            else:
                raise Exception("init.sql not found in sql/init directory. Required for setup.")
            
            # schema files
            schema_files = [os.path.join(init_dir, f) for f in os.listdir(init_dir) if os.path.isfile(os.path.join(init_dir, f))]
            schema_files.remove(init_file)
            
            for file in schema_files:    
                cursor.execute(open(file, "r").read())
                
            conn.commit()

        finally:
            cls.release_connection(conn)

    @classmethod
    def release_connection(cls, conn):
        if cls._pool:
            cls._pool.putconn(conn)
