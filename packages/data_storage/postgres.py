import concurrent.futures
from collections import defaultdict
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
        except Exception as e:
            self.log.error(f"Error getting pool connection from the database, {e}")
            self.conn = None
            raise e
        
        
    def __del__(self):
        DatabaseManager.release_connection(self.conn)


    def get_last_price(self):
        try:
            cursor = self.conn.cursor()
            query = f"SELECT * FROM price_retrieval ORDER BY retrieval_timestamp DESC LIMIT 1"
            
            cursor.execute(query)
            result = cursor.fetchall()
            
            cursor.close()
            return None if not result else self.get_spot_prices(ids=[result[0][0]])[0]
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_last_price: {e}")
            return None

    def get_spot_prices(self, ids: 'list[int]' = None, regions: 'list[str]' = None, av_zones: 'list[str]' = None, instance_types: 'list[str]' = None, product_descriptions: 'list[str]' = None,
                        spot_prices: 'list[float]' = None, price_timestamp: 'tuple[datetime, datetime]' = None,
                        retrieval_timestamp: 'tuple[datetime, datetime]' = None, limit: int = None, offset: int = None) -> 'list[tuple]':
        try:
            cursor = self.conn.cursor()
            
            query = "SELECT id, region, av_zone, instance_type, product_description, spot_price, price_timestamp AT TIME ZONE 'UTC' AS utc_price_timestamp, retrieval_timestamp AT TIME ZONE 'UTC' AS utc_retrieval_timestamp FROM spot_prices WHERE 1=1"  # Start with a valid SQL query.
            # Check each parameter and add corresponding conditions to the query.
            if ids:
                query += f" AND id IN ({','.join([str(id) for id in ids])})"                
            if regions:
                regions_str = ','.join([f"'{region}'" for region in regions])
                query += f" AND region IN ({regions_str})"
            if av_zones:
                av_zones_str = ','.join([f"'{av_zone}'" for av_zone in av_zones])
                query += f" AND av_zone IN ({av_zones_str})"
            if instance_types:
                instance_types_str = ','.join([f"'{instance_type}'" for instance_type in instance_types])
                query += f" AND instance_type IN ({instance_types_str})"
            if product_descriptions:
                product_descriptions_str = ','.join([f"'{product_description}'" for product_description in product_descriptions])
                query += f" AND product_description IN ({product_descriptions_str})"
            if spot_prices is not None:
                query += f" AND spot_price IN ({','.join([str(spot_price) for spot_price in spot_prices])})"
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
            
            if limit:
                query += f" LIMIT {limit}"
            if offset:
                query += f" OFFSET {offset}"
            
            cursor.execute(query)
            results = cursor.fetchall()
            
            cursor.close()
            return results
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error retrieving data: {e}")
            return []
    
    
    def get_on_demand_prices(self, region: str = None, instance_type: str = None, product_description: str = None, 
                             on_demand_price: float = None, limit: int = None, offset: int = None) -> 'list[tuple]':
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

            if limit:
                query += f" LIMIT {limit}"
            if offset:
                query += f" OFFSET {offset}"
                
            cursor.execute(query)
            results = cursor.fetchall()
            
            cursor.close()
            return results
        
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error retrieving data: {e}")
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
 

    def get_regions(self, spot: bool = None):
        try:
            cursor = self.conn.cursor()

            spot_query = "SELECT DISTINCT region FROM spot_prices"
            on_demand_query = "SELECT DISTINCT region FROM on_demand_prices"
            
            if spot is True or spot is None:
                cursor.execute(spot_query)
                spot_results = cursor.fetchall()

                spot_regions = [region[0] for region in spot_results]

            if spot is False or spot is None:
                cursor.execute(on_demand_query)
                on_demand_results = cursor.fetchall()

                demand_regions = [region[0] for region in on_demand_results]

            cursor.close()
            
            if spot is None:
                return (spot_regions, demand_regions)
            elif spot is True:
                return spot_regions
            elif spot is False:
                return demand_regions
        
        except:
            self.log.error(f"Error in get_regions")
            return []

    
    def get_av_zones(self, region: str = None) -> 'tuple[list, list]':
        try:
            cursor = self.conn.cursor()

            spot_query = "SELECT DISTINCT region, av_zone FROM spot_prices"
            on_demand_query = "SELECT DISTINCT region FROM on_demand_prices"
            if region:
                spot_query += f" WHERE region='{region}'"
                on_demand_query += f" WHERE region='{region}'"

            cursor.execute(spot_query)
            spot_results = cursor.fetchall()
            cursor.close()

            if region:
                spot_az = [tuple[1] for tuple in spot_results]
            else:
                spot_az = defaultdict(list)
                for region, av_zone in spot_results:
                    spot_az[region].append(av_zone)
                spot_az = dict(spot_az)

            return spot_az

        except:
            self.log.error(f"Error retrieving regions and availability zones")
            return []


    def get_instance_types(self, spot: bool, region: str = None):
        try:
            cursor = self.conn.cursor()

            table = "raw_spot_prices" if spot else "on_demand_prices"
            query = f"SELECT DISTINCT instance_type FROM {table}"
            if region:
                query += f" WHERE region='{region}'"
            
            cursor.execute(query)
            result = cursor.fetchall()
            cursor.close()
            
            its = [it[0] for it in result]
            return its
        
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_instance_types: {e}")
            return []


    def get_product_descriptions(self, spot: bool, region: str = None):
        try:
            cursor = self.conn.cursor()
            
            table = "raw_spot_prices" if spot else "on_demand_prices"
            query = f"SELECT DISTINCT product_description FROM {table}"
            if region:
                query += f" WHERE region='{region}'"
            
            cursor.execute(query)
            result = cursor.fetchall()
            cursor.close()

            pds = [pd[0] for pd in result]
            return pds
        
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_product_descriptions: {e}")
            return []
   
    
    def get_num_prices(self, spot: bool, region: str = None):
        try:
            cursor = self.conn.cursor()

            table = "raw_spot_prices" if spot else "on_demand_prices"
            query = f"SELECT COUNT(*) FROM {table}"
            if region:
                query += f" WHERE region='{region}'"

            cursor.execute(query)
            result = cursor.fetchone()

            cursor.close()
            return result[0]

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_num_prices: {e}")
            return 0

    
    def insert_non_existent_prices(self, region: str, prices: 'list[tuple]', spot: bool):
        try:
            cursor = self.conn.cursor()
            
            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/non_existent_prices.sql")
            cursor.executemany(open(insert_file, "r").read(), [(spot,) + price for price in prices])
            
            self.conn.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} non existent prices for region \"{region}\"")
            
            cursor.close()
            return total_rows
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_non_existent_prices: {e}")
            self.conn.rollback()  # Rollback the current transaction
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
            self.conn.rollback()  # Rollback the current transaction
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
            self.conn.rollback()  # Rollback the current transaction
            return 0


    def insert_spot_prices(self, region: str, spot_array: 'list[tuple]') -> int:
        try:
            cursor = self.conn.cursor()
            
            if len(spot_array[0]) == 6:
                insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/raw_spot_price.sql")            
            elif len(spot_array[0]) == 7:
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
            self.conn.rollback()  # Rollback the current transaction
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
            self.conn.rollback()  # Rollback the current transaction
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
            self.conn.rollback()  # Rollback the current transaction
            return 0


    def insert_retrieval_log(self, task_id: str, log: dict, start_time: datetime, end_time: datetime) -> None:
        try:
            cursor = self.conn.cursor()

            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/log_retrieval.sql")
            cursor.execute(open(insert_file, "r").read(), (
                task_id,
                log['region'],
                log['num_prices'],
                log['num_az'],
                log['num_it'],
                start_time,
                end_time,
                task_id
            ))
            
            self.conn.commit()
            cursor.close()

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_retrieval_log: {e}")
            self.conn.rollback()  # Rollback the current transaction
    
    def insert_non_existent_prices_log(self, task_id: str, region: str, stats: dict, start_time: datetime, spot: bool) -> None:
        try:
            cursor = self.conn.cursor()
            
            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/log_control.sql")
            cursor.execute(open(insert_file, "r").read(), (
                task_id,
                spot,
                region,
                stats['num_combinations'],
                stats['num_missing'],
                stats['num_retrieved'],
                stats['num_non_existent'],
                start_time,
                task_id
            ))

            self.conn.commit()
            cursor.close()
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_non_existent_prices_log: {e}")
            self.conn.rollback()  # Rollback the current transaction

    def new_task(self, user_id: str, task: str, ip: str) -> str:
        try:
            cursor = self.conn.cursor()
            query = f"INSERT INTO task_logs (user_id, task_type, ip, exec_start) VALUES ('{user_id}', '{task}'::task_type, '{ip}', NOW() AT TIME ZONE 'UTC') RETURNING id;"
        
            cursor.execute(query)
            task_id = cursor.fetchone()[0]
            cursor.close()
            
            self.conn.commit()
            return task_id

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in new_task: {e}")
            self.conn.rollback()  # Rollback the current transaction
            return None
        
    def attributes_region(self, region: str, spot: bool):
        overview = {
            'num_prices': int,
            'az': [],
            'product_description': [],
            'instance_type': [],
        }
        if spot:
            overview['az'] += self.get_av_zones(region)
        
        overview['num_prices'] = self.get_num_prices(spot=spot, region=region)
        overview['product_description'] = self.get_product_descriptions(spot=spot, region=region)  
        overview['instance_type'] = self.get_instance_types(spot=spot, region=region)
                        
        return region, overview
    

    def attributes_regions(self, spot: bool):
        try:
            info = defaultdict(dict)
            
            regions = self.get_regions(spot=spot)
            futures = []
            with concurrent.futures.ThreadPoolExecutor() as exec:
                for region in regions:
                    pg = PostgresClient(self.log)
                    futures.append(exec.submit(pg.attributes_region, region, spot=spot))
                
            for future in concurrent.futures.as_completed(futures):
                region, result = future.result()
                info[region] = result
            
            return info
            
        except (Exception) as e:
            self.log.error(f"Error in overview: {e}")
    
    def overview(self, spot: bool):
        try:
            overview = defaultdict(dict)
            regions = self.get_av_zones() if spot else self.get_regions()

            overview['num_regions'] = len(regions)
            overview['num_instance_type'] = len(self.get_instance_types(spot=spot))
            overview['num_product_description'] = len(self.get_product_descriptions(spot=spot))
            if spot:
                for region, azs in regions.items():
                    overview['num_az'] += len(azs)
                    overview['prices'][region] = self.get_num_prices(spot=spot, region=region)
            else:
                for region in regions:
                    overview['prices'][region] = self.get_num_prices(spot=spot, region=region)

            return overview
            
        except (Exception) as e:
            self.log.error(f"Error in overview: {e}")
    
    ########################### USER ###########################        
    def create_user(self, email: str, roles: 'list[str]' = None):
        roles = ['data'] if roles is None else roles
        try:
            cursor = self.conn.cursor()

            insert_file = os.path.join(os.path.dirname(__file__), "sql/insert/create_user.sql")      
            cursor.execute(open(insert_file, "r").read(), (email, roles))

            self.conn.commit()
            cursor.close()
            self.log.info("Created user with email " + email)
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in create_user: {e}")
            self.conn.rollback()  # Rollback the current transaction
    
    
    def get_user(self, email: str):
        try:
            cursor = self.conn.cursor()
            query = f"SELECT * FROM users WHERE email='{email}'"
        
            cursor.execute(query)
            user = cursor.fetchone()
            cursor.close()
            
            if user is None: 
                return None
            
            user = {
                'id': user[0],
                'email': user[1],
                'roles': parse_pg_array(user[2]),
                'active': user[3],
            }
            self.log.info(user)
            if not user['active']:
                return False
            else:
                return user
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_user: {e}")
            raise e
        
    
    def get_user_by_id(self, id: str):
        try:
            cursor = self.conn.cursor()
            query = f"SELECT * FROM users WHERE id='{id}'"
        
            cursor.execute(query)
            user = cursor.fetchone()
            cursor.close()
            
            if user is None: 
                return None
            
            user = {
                'id': user[0],
                'email': user[1],
                'roles': parse_pg_array(user[2]),
                'active': user[3],
            }
            self.log.info(user)
            if not user['active']:
                return False
            else:
                return user
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_user: {e}")
            raise e
    
    
    def get_role(self, email: str):
        try:
            cursor = self.conn.cursor()
            query = f"SELECT roles FROM users WHERE email='{email}'"
        
            cursor.execute(query)
            role = cursor.fetchone()
            cursor.close()
            
            return role
            
        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_role: {e}")
            return ()
     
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
            # port = str(os.getenv('DB_PORT'))
            cls._pool = psycopg2.pool.ThreadedConnectionPool(5, 35, 
                host=host, 
                user=user, 
                password=password, 
                dbname=dbname,
                # port=port
            )
            cls.init_db()
            
        conn = cls._pool.getconn()
        if conn is None:
            raise Exception('Connection failed')

        return conn

    @classmethod
    def init_db(cls):
        try:
            conn = cls.get_connection()
            cursor = conn.cursor()
            
            init_dir = os.path.join(os.path.dirname(__file__), "sql/init")
            # initialize database
            init_file = os.path.join(init_dir, "0_init.sql")
            if init_file:
                cursor.execute(open(init_file, "r").read())
            else:
                raise Exception(
                    "0_init.sql not found in sql/init directory. Required for setup.")
            
            # schema files
            schema_files = [os.path.join(init_dir, f) for f in os.listdir(init_dir) if os.path.isfile(os.path.join(init_dir, f))]
            schema_files.remove(init_file)
            
            for file in schema_files:    
                cursor.execute(open(file, "r").read()) 
            conn.commit()
            cursor.close()

        except Exception as e:
            print(e)
            raise e

        finally:
            cls.release_connection(conn)

    @classmethod
    def release_connection(cls, conn):
        if cls._pool:
            cls._pool.putconn(conn)


def parse_pg_array(array_str):
    # Remove the outer curly braces and split the string into a list at the commas
    return array_str.strip('{}').split(',')
