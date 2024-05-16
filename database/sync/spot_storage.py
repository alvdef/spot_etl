from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
import psycopg2.pool
import os

from models import RawSpotPrice
from models.index import OnDemandPrice
from ..interfaces import AbstractSpotStorage
from .database_manager import Psycopg2DatabaseManager


class SyncSpotStorage(AbstractSpotStorage):
    def __init__(self) -> None:
        """
        Initializes a new postgres connection object with the given connection parameters.
        """
        self.sql_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sql")

    def _fetch_one(self, query: str, args: Tuple) -> Optional[Tuple[Any, ...]]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()
        try:
            cursor.execute(query, args)
            result = cursor.fetchone()
            connection.commit()

        except (psycopg2.Error, Exception) as e:
            print(f"Error in _execute: {e}")
            connection.rollback()
            result = None
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)
        return result

    def _fetch_all(self, query: str, args: Tuple) -> Optional[List[Tuple[Any, ...]]]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()
        try:
            cursor.execute(query, args)
            result = cursor.fetchall()
            connection.commit()

        except (psycopg2.Error, Exception) as e:
            print(f"Error in _execute: {e}")
            connection.rollback()
            result = None
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)
        return result

    def _execute_one(self, query: str, args: Tuple) -> None:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()
        try:
            cursor.execute(query, args)
            connection.commit()

        except (psycopg2.Error, Exception) as e:
            print(f"Error in _execute: {e}")
            connection.rollback()
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)

    def _execute_many(self, query: str, list_args: List[Tuple]) -> int:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()
        try:
            cursor.executemany(query, list_args)
            connection.commit()

        except (psycopg2.Error, Exception) as e:
            if "duplicate key value violates unique constraint" not in str(e):
                print(f"Error in _execute, {list_args[0]}: {e}")
                connection.rollback()
                return 0
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)
        return cursor.rowcount

    def get_last_retrieval_timestamp(self) -> Optional[datetime]:
        query = """
            SELECT end_time AT TIME ZONE 'UTC' AS utc_retrieval_timestamp FROM retrieval_logs WHERE task_status='finished' ORDER BY end_time DESC LIMIT 1;
        """
        result = self._fetch_one(query, ())
        return result[0] if result else None

    def get_spot_prices(
        self,
        ids: Optional[List[int]] = None,
        regions: Optional[List[str]] = None,
        av_zones: Optional[List[str]] = None,
        instance_types: Optional[List[str]] = None,
        product_descriptions: Optional[List[str]] = None,
        price_timestamp: Optional[Tuple[datetime, datetime]] = None,
        retrieval_timestamp: Optional[Tuple[datetime, datetime]] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> Optional[List[Tuple]]:
        # TODO: Refactor this to use a dictionary instead of a bunch of optional parameters
        # TODO: REFACTOR FOR RETRIEVAL TIMESTAMP
        pass
        query = """
            SELECT id, region, av_zone, instance_type, product_description, spot_price,
            price_timestamp AT TIME ZONE 'UTC' AS utc_price_timestamp,
            retrieval_timestamp AT TIME ZONE 'UTC' AS utc_retrieval_timestamp
            FROM spot_prices WHERE 1=1
        """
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

        if price_timestamp and price_timestamp != ("", ""):
            start_time, end_time = price_timestamp
            if start_time:
                query += f" AND price_timestamp >= '{start_time}' AT TIME ZONE 'UTC'"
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
                query += f" AND retrieval_timestamp < '{end_time}' AT TIME ZONE 'UTC'"
            if not start_time and end_time:
                raise Exception("retrieval_timestamp end provided without start")

        if limit:
            query += f" LIMIT {limit}"
        if offset:
            query += f" OFFSET {offset}"

        results = self._fetch_all(query, ())
        return results

    def get_regions(self, spot: Optional[bool] = None) -> List:
        query = """
            SELECT DISTINCT region FROM region_av_zone
        """
        result = self._fetch_all(query, ())
        regions = [region[0] for region in result] if result else []
        return regions

    def get_av_zones(self, region: str) -> List[str]:
        query = """
            SELECT av_zone FROM region_av_zone WHERE region=%s
        """
        result = self._fetch_all(query, (region,))
        azs = [az[0] for az in result] if result else []
        return azs

    def get_instance_types(self, region: Optional[str] = None) -> Dict[str, List[str]]:
        if region:
            query = """
                SELECT DISTINCT region, instance_type FROM instance_locations WHERE region = %s
            """
            args = (region,)
        else:
            query = """
                SELECT DISTINCT region, instance_type FROM instance_locations
            """
            args = ()

        result = self._fetch_all(query, args)
        if result is None:
            return {}

        instances_dict = {}
        seen_instances = set()
        for region, instance_type in result:
            if region == "us-east-1":
                if region not in instances_dict:
                    instances_dict[region] = []
                instances_dict[region].append(instance_type)
                seen_instances.add(instance_type)

        for region, instance_type in result:
            if region != "us-east-1" and instance_type not in seen_instances:
                if region not in instances_dict:
                    instances_dict[region] = []
                instances_dict[region].append(instance_type)
                seen_instances.add(instance_type)

        return instances_dict

    def insert_on_demand_prices(self, prices: List[OnDemandPrice]) -> int:
        query = """
            WITH ins AS (
                SELECT id
                FROM instance_locations
                WHERE region = %s AND instance_type = %s AND product_description = %s
            )
            INSERT INTO on_demand_prices (id_instance, on_demand_price)
            SELECT id, %s FROM ins
            ON CONFLICT (id_instance) DO UPDATE
            SET on_demand_price = EXCLUDED.on_demand_price;
        """
        return self._execute_many(query, prices)

    def insert_spot_prices(self, region: str, spot_array: List[RawSpotPrice]) -> int:
        if not spot_array:
            print(f"Insertion. {region} - no prices")
            return 0
        elif len(spot_array[0]) != 6:
            print("Invalid number of elements in spot price Tuple")
            return 0

        query = """
            WITH ins AS (
                INSERT INTO instance_locations (region, av_zone, instance_type, product_description)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (region, av_zone, instance_type, product_description)
                DO UPDATE SET region = EXCLUDED.region
                RETURNING id
            )
            INSERT INTO spot_prices (id_instance, spot_price, price_timestamp)
            VALUES ((SELECT id FROM ins), %s, %s AT TIME ZONE 'UTC')
            ON CONFLICT (id_instance, price_timestamp) DO NOTHING;
        """
        return self._execute_many(query, spot_array)

    def insert_instance_details(self, instance_details) -> int:
        query = """
            INSERT INTO instance_details (instance_type, vcpu, memory, mem_per_vcpu, architectures)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (instance_type) DO NOTHING;
        """
        args = [
            (
                instance_type,
                details["VCpusPerMachine"],
                details["RAMPerMachine"],
                (
                    details["RAMPerMachine"] / details["VCpusPerMachine"]
                    if details["VCpusPerMachine"]
                    else None
                ),
                details["Architectures"],
            )
            for instance_type, details in instance_details.items()
        ]
        return self._execute_many(query, args)

    def insert_new_task(
        self,
        task: str,
        user_id: Optional[str] = None,
        ip: Optional[str] = None,
        task_id: Optional[str] = None,
    ) -> Optional[str]:
        if task_id:
            query = """
                INSERT INTO task_logs (id, user_id, task_type, task_status, ip)
                VALUES (%s, %s, %s::task_type, 'running'::task_status, %s) RETURNING id;
            """
            args = (task_id, user_id, task, ip)
        else:
            query = """
                INSERT INTO task_logs (user_id, task_type, task_status, ip)
                VALUES (%s, %s::task_type, 'running'::task_status, %s) RETURNING id;
            """
            args = (user_id, task, ip)

        result = self._fetch_one(query, args)
        return result[0] if result else None

    def insert_retrieval_log(
        self, task_id: str, log: dict, start_time: datetime, end_time: datetime
    ) -> None:
        query_retieval = """
            INSERT INTO retrieval_logs (
                task_id, region, num_prices, num_az, num_it, start_time, end_time
            ) VALUES (%s, %s, %s, %s, %s, %s AT TIME ZONE 'UTC', %s AT TIME ZONE 'UTC');
        """
        self._execute_one(
            query_retieval,
            (
                task_id,
                log["region"],
                log["num_prices"],
                log["num_az"],
                log["num_it"],
                start_time,
                end_time,
            ),
        )

        query_task = """
            UPDATE task_logs
            SET
                exec_finish = NOW() AT TIME ZONE 'UTC',
                task_status = 'finish'::task_status
            WHERE id = %s;
        """
        self._execute_one(query_task, (task_id,))
