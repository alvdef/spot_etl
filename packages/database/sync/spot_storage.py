from typing import Dict, List, Optional, Tuple
import concurrent.futures
from collections import defaultdict
from datetime import datetime, timedelta
from logging import Logger
import psycopg2.pool
import os

from ..interfaces import AbstractSpotStorage
from .database_manager import Psycopg2DatabaseManager
from packages.utils import EmptyLogger


class SyncSpotStorage(AbstractSpotStorage):
    def __init__(self, logger: Logger = EmptyLogger()) -> None:
        """
        Initializes a new postgres connection object with the given connection parameters.

        Parameters:
        - logger: An instance of a logger object to use for logging.
        """
        self.log = logger
        self.sql_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sql")

    def get_last_price(self):
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = f"SELECT * FROM price_retrieval ORDER BY retrieval_timestamp DESC LIMIT 1"

            cursor.execute(query)
            result = cursor.fetchall()

            cursor.close()
            return None if not result else self.get_spot_prices(ids=[result[0][0]])[0]

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_last_price: {e}")
            return None

    def get_spot_prices(
        self,
        ids: Optional[List[int]] = None,
        regions: Optional[List[str]] = None,
        av_zones: Optional[List[str]] = None,
        instance_types: Optional[List[str]] = None,
        product_descriptions: Optional[List[str]] = None,
        spot_prices: Optional[List[float]] = None,
        price_timestamp: Optional[Tuple[datetime, datetime]] = None,
        retrieval_timestamp: Optional[Tuple[datetime, datetime]] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Tuple]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = "SELECT id, region, av_zone, instance_type, product_description, spot_price, price_timestamp AT TIME ZONE 'UTC' AS utc_price_timestamp, retrieval_timestamp AT TIME ZONE 'UTC' AS utc_retrieval_timestamp FROM spot_prices WHERE 1=1"  # Start with a valid SQL query.
            # Check each parameter and add corresponding conditions to the query.
            if ids:
                query += f" AND id IN ({','.join([str(id) for id in ids])})"

            if regions and regions != [""]:
                regions_str = ",".join([f"'{region}'" for region in regions])
                query += f" AND region IN ({regions_str})"

            if av_zones and av_zones != [""]:
                av_zones_str = ",".join([f"'{av_zone}'" for av_zone in av_zones])
                query += f" AND av_zone IN ({av_zones_str})"

            if instance_types and instance_types != [""]:
                instance_types_str = ",".join(
                    [f"'{instance_type}'" for instance_type in instance_types]
                )
                query += f" AND instance_type IN ({instance_types_str})"

            if product_descriptions and product_descriptions != [""]:
                product_descriptions_str = ",".join(
                    [
                        f"'{product_description}'"
                        for product_description in product_descriptions
                    ]
                )
                query += f" AND product_description IN ({product_descriptions_str})"

            if spot_prices and spot_prices != [""]:
                prices_str = ",".join([str(spot_price) for spot_price in spot_prices])
                query += f" AND spot_price IN ({prices_str})"

            if price_timestamp and price_timestamp != ("", ""):
                start_time, end_time = price_timestamp
                if start_time:
                    query += (
                        f" AND price_timestamp >= '{start_time}' AT TIME ZONE 'UTC'"
                    )
                if end_time:
                    query += f" AND price_timestamp < '{end_time}' AT TIME ZONE 'UTC'"
                if not start_time and end_time:
                    raise Exception("price_timestamp end provided without start")
            if retrieval_timestamp and retrieval_timestamp != ("", ""):
                start_time, end_time = retrieval_timestamp
                if start_time:
                    query += (
                        f" AND retrieval_timestamp >= '{start_time}' AT TIME ZONE 'UTC'"
                    )
                if end_time:
                    query += (
                        f" AND retrieval_timestamp < '{end_time}' AT TIME ZONE 'UTC'"
                    )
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
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_on_demand_prices(
        self,
        region: Optional[str] = None,
        instance_type: Optional[str] = None,
        product_description: Optional[str] = None,
        on_demand_price: Optional[float] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Tuple]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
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
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_spot_price_curation(self, start: datetime) -> list:
        # retieval es una hora menos que start (el ultimo retrieval que se hizo)
        # start y end son las horas para las que buscamos nuevos precios
        end = start + timedelta(hours=1)
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query_last_prices = (
                f"SELECT id, region, av_zone, instance_type, product_description, price_timestamp"
                f" FROM raw_spot_prices WHERE price_timestamp >= '{start}' AT TIME ZONE 'UTC' AND price_timestamp < '{end}' AT TIME ZONE 'UTC'"
            )

            cursor.execute(query_last_prices)
            last_prices = cursor.fetchall()  # Fetch the raw spot prices data

            cursor.close()
            return last_prices

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_spot_prices_curation: {e}")
            return []
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_non_existent_prices(self, spot: bool, region: Optional[str] = None):
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = (
                f"SELECT region, av_zone, instance_type, product_description "
                f"FROM non_existent_prices WHERE spot = '{spot}'"
            )
            if region:
                query += f" AND region = '{region}'"

            cursor.execute(query)
            non_existent_prices = cursor.fetchall()  # Fetch the raw spot prices data

            cursor.close()
            return non_existent_prices

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_non_existent_prices: {e}")
            return []
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_regions(self, spot: Optional[bool] = None):
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = f"SELECT DISTINCT region FROM {'spot_prices' if spot else 'on_demand_prices'}"

            cursor.execute(query)
            results = cursor.fetchall()
            cursor.close()

            spot_regions = [region[0] for region in results]
            return spot_regions

        except:
            self.log.error(f"Error in get_regions")
            return []
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_region_av_zones(self, region: str) -> List[str]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = (
                "SELECT DISTINCT region, av_zone FROM raw_spot_prices WHERE region=%s"
            )
            cursor.execute(query, region)
            spot_results = cursor.fetchall()
            cursor.close()

            spot_az = [tuple[1] for tuple in spot_results]
            return spot_az

        except:
            self.log.error(f"Error retrieving regions and availability zones")
            return []
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_all_av_zones(self) -> Dict[str, List[str]]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = (
                "SELECT DISTINCT region, av_zone FROM raw_spot_prices WHERE region=%s"
            )

            cursor.execute(query)
            spot_results = cursor.fetchall()
            cursor.close()

            spot_az = defaultdict(list)
            for region, av_zone in spot_results:
                spot_az[region].append(av_zone)
            spot_az = dict(spot_az)
            return spot_az

        except:
            self.log.error(f"Error retrieving regions and availability zones")
            return {}
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_instance_types(self, spot: bool, region: Optional[str] = None) -> List[str]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = f"SELECT DISTINCT instance_type FROM {'raw_spot_prices' if spot else 'on_demand_prices'}"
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
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_product_descriptions(
        self, spot: bool, region: Optional[str] = None
    ) -> List[str]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = f"SELECT DISTINCT product_description FROM {'raw_spot_prices' if spot else 'on_demand_prices'}"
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
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def get_num_prices(self, spot: bool, region: Optional[str] = None) -> int:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            query = f"SELECT COUNT(*) FROM {'raw_spot_prices' if spot else 'on_demand_prices'}"
            if region:
                query += f" WHERE region='{region}'"

            cursor.execute(query)
            result = cursor.fetchone()

            cursor.close()
            return result[0]

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in get_num_prices: {e}")
            return 0
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def insert_non_existent_prices(self, prices: List[Tuple], spot: bool) -> int:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            insert_file = os.path.join(self.sql_dir, "insert/non_existent_prices.sql")
            cursor.executemany(
                open(insert_file, "r").read(), [(spot,) + price for price in prices]
            )

            connection.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} non existent prices")

            cursor.close()
            return total_rows

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_non_existent_prices: {e}")
            connection.rollback()
            return 0
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def insert_on_demand_prices(self, prices: List[Tuple]) -> int:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            insert_file = os.path.join(self.sql_dir, "insert/on_demand_price.sql")
            cursor.executemany(open(insert_file, "r").read(), prices)

            connection.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} on_demand prices into the database")

            cursor.close()
            return total_rows

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_on_demand_prices: {e}")
            connection.rollback()
            return 0
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def insert_curated_ids(self, ids: List[int], timestamp: datetime) -> int:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            insert_file = os.path.join(self.sql_dir, "insert/curated_price_id.sql")
            cursor.executemany(
                open(insert_file, "r").read(), [(id, timestamp) for id in ids]
            )

            connection.commit()
            total_rows = cursor.rowcount
            self.log.info(
                f'Inserted {total_rows} completed prices into the database for timestamp "{timestamp}"'
            )

            cursor.close()
            return total_rows

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_curated_ids: {e}")
            (
                connection.rollback()
                if not connection.closed
                else self.log.error("Connection closed")
            )  # Rollback the current transaction
            return 0
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def insert_spot_prices(self, region: str, spot_array: List[Tuple]) -> int:
        if not spot_array:
            self.log.info(f'No spot prices to insert for region "{region}"')
            return 0

        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            if len(spot_array[0]) == 6:
                insert_file = os.path.join(self.sql_dir, "insert/raw_spot_price.sql")
            elif len(spot_array[0]) == 7:
                insert_file = os.path.join(
                    self.sql_dir, "insert/complete_spot_price.sql"
                )
            else:
                raise Exception("Invalid number of elements in spot price tuple")

            cursor.executemany(open(insert_file, "r").read(), spot_array)

            connection.commit()
            total_rows = cursor.rowcount
            self.log.info(
                f'Inserted {total_rows} rows into the database for region "{region}"'
            )

            cursor.close()
            return total_rows

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_spot_prices: {e}", exc_info=True)
            (
                connection.rollback()
                if not connection.closed
                else self.log.error("Connection closed")
            )  # Rollback the current transaction
            return 0
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def insert_price_stats(self, stats: List[Tuple]) -> int:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            insert_file = os.path.join(self.sql_dir, "insert/price_stats.sql")
            cursor.executemany(open(insert_file, "r").read(), stats)

            connection.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} stats.")

            cursor.close()
            return total_rows

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_price_stats: {e}")
            connection.rollback()
            return 0
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def insert_price_frequency(self, stats: List[Tuple]) -> int:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            insert_file = os.path.join(self.sql_dir, "insert/price_frequency.sql")
            cursor.executemany(open(insert_file, "r").read(), stats)

            connection.commit()
            total_rows = cursor.rowcount
            self.log.info(f"Inserted {total_rows} stats.")

            cursor.close()
            return total_rows

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_price_stats: {e}")
            connection.rollback()
            return 0
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def insert_retrieval_log(
        self, task_id: str, log: dict, start_time: datetime, end_time: datetime
    ) -> None:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            insert_file = os.path.join(self.sql_dir, "insert/log_retrieval.sql")
            cursor.execute(
                open(insert_file, "r").read(),
                (
                    task_id,
                    log["region"],
                    log["num_prices"],
                    log["num_az"],
                    log["num_it"],
                    start_time,
                    end_time,
                    task_id,
                ),
            )

            connection.commit()
            cursor.close()

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_retrieval_log: {e}")
            connection.rollback()
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def insert_non_existent_prices_log(
        self, task_id: str, region: str, stats: dict, start_time: datetime, spot: bool
    ) -> None:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()

        try:
            insert_file = os.path.join(self.sql_dir, "insert/log_control.sql")
            cursor.execute(
                open(insert_file, "r").read(),
                (
                    task_id,
                    spot,
                    region,
                    stats["num_combinations"],
                    stats["num_missing"],
                    stats["num_retrieved"],
                    stats["num_non_existent"],
                    start_time,
                    task_id,
                ),
            )

            connection.commit()
            cursor.close()

        except (psycopg2.Error, Exception) as e:
            self.log.error(f"Error in insert_non_existent_prices_log: {e}")
            connection.rollback()
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def attributes_one_region(self, region: str, spot: bool):
        overview = {
            "num_prices": int,
            "az": [],
            "product_description": [],
            "instance_type": [],
        }
        if spot:
            overview["az"] += self.get_region_av_zones(region)

        overview["num_prices"] = self.get_num_prices(spot=spot, region=region)
        overview["product_description"] = self.get_product_descriptions(
            spot=spot, region=region
        )
        overview["instance_type"] = self.get_instance_types(spot=spot, region=region)

        return region, overview

    def attributes_all_regions(self, spot: bool):
        try:
            info = defaultdict(dict)

            regions = self.get_regions(spot=spot)
            futures = []
            with concurrent.futures.ThreadPoolExecutor() as exec:
                for region in regions:
                    pg = SyncSpotStorage(self.log)
                    futures.append(
                        exec.submit(pg.attributes_one_region, region, spot=spot)
                    )

            for future in concurrent.futures.as_completed(futures):
                region, result = future.result()
                info[region] = result

            return info

        except Exception as e:
            self.log.error(f"Error in overview: {e}")

    def attributes_general(self, spot: bool):
        try:
            info = {}

            info["regions"] = self.get_regions(spot=spot)
            info["instance_types"] = self.get_instance_types(spot=spot)
            info["product_descriptions"] = self.get_product_descriptions(spot=spot)

            return info

        except Exception as e:
            self.log.error(f"Error in overview: {e}")

    def overview(self, spot: bool):
        try:
            overview = {
                "num_az": 0,
                "num_regions": 0,
                "num_instance_type": 0,
                "num_product_description": 0,
                "prices": defaultdict(int),
            }

            if spot:
                regions = self.get_all_av_zones()
                for region, azs in regions.items():
                    overview["num_az"] += len(azs)
                    overview["prices"][region] = self.get_num_prices(
                        spot=spot, region=region
                    )
            else:
                regions = self.get_regions(spot=spot)
                for region in regions:
                    overview["prices"][region] = self.get_num_prices(
                        spot=spot, region=region
                    )
            overview["num_regions"] = len(regions)
            overview["num_instance_type"] = len(self.get_instance_types(spot=spot))
            overview["num_product_description"] = len(
                self.get_product_descriptions(spot=spot)
            )
            return overview

        except Exception as e:
            self.log.error(f"Error in overview: {e}", exc_info=True)
