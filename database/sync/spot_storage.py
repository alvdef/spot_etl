from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
import psycopg2.pool
import os

from models import RawSpotPrice, InterruptionDict, OnDemandPrice, OrderCriteria
from ..interfaces import AbstractSpotStorage
from .database_manager import Psycopg2DatabaseManager


class SyncSpotStorage(AbstractSpotStorage):
    def __init__(self) -> None:
        """
        Initializes a new postgres connection object with the given connection parameters.
        """
        self.sql_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sql")

    def _fetch_one(
        self, query: str, args: Optional[Tuple] = ()
    ) -> Optional[Tuple[Any, ...]]:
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

    def _fetch_all(
        self, query: str, args: Optional[Tuple] = ()
    ) -> Optional[List[Tuple[Any, ...]]]:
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

    def _fetch_all_columns(
        self, query: str, args: Optional[Tuple] = None
    ) -> Optional[List[Dict[str, Any]]]:
        connection = Psycopg2DatabaseManager.get_connection()
        cursor = connection.cursor()
        try:
            cursor.execute(query, args)
            columns = [desc[0] for desc in cursor.description]  # type: ignore
            result = [dict(zip(columns, row)) for row in cursor.fetchall()]
            connection.commit()

        except (psycopg2.Error, Exception) as e:
            print(f"Error in _execute: {e}")
            connection.rollback()
            result = None
        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)
        return result

    def _execute_one(self, query: str, args: Optional[Tuple] = ()) -> None:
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
            print(e)

        finally:
            cursor.close()
            Psycopg2DatabaseManager.release_connection(connection)
        return cursor.rowcount

    def get_last_retrieval_timestamp(self) -> Optional[datetime]:
        query = """
            WITH region_count AS (
                SELECT COUNT(DISTINCT region) AS total_regions FROM region_av_zone
            )
            SELECT end_time AS utc_retrieval_timestamp
            FROM retrieval_logs
            WHERE num_prices > 0
            GROUP BY end_time
            HAVING COUNT(DISTINCT region) = (SELECT total_regions FROM region_count)
            ORDER BY end_time DESC
            LIMIT 1;
            """
        result = self._fetch_one(query)
        return result[0] if result else None

    def get_spot_prices(
        self,
        region: Optional[str] = None,
        av_zone: Optional[str] = None,
        instance_type: Optional[str] = None,
        product_description: Optional[str] = None,
        price_timestamp: Optional[Tuple[datetime, datetime]] = None,
        order_by: Optional[OrderCriteria] = OrderCriteria.NO_ORDER,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> Optional[List[RawSpotPrice]]:
        query_parts = [
            "SELECT region, av_zone, instance_type, product_description, spot_price, price_timestamp FROM price WHERE 1=1"
        ]
        params = []

        for param, column in [
            (region, "region"),
            (av_zone, "av_zone"),
            (instance_type, "instance_type"),
            (product_description, "product_description"),
        ]:
            if param:
                query_parts.append(f" AND {column} = %s")
                params.append(param)

        if price_timestamp and any(price_timestamp):
            start_time, end_time = price_timestamp
            if start_time:
                query_parts.append(" AND price_timestamp >= %s")
                params.append(start_time)
            if end_time:
                query_parts.append(" AND price_timestamp < %s")
                params.append(end_time)

        if limit:
            query_parts.append(" LIMIT %s")
            params.append(limit)
        if offset:
            query_parts.append(" OFFSET %s")
            params.append(offset)

        if order_by == OrderCriteria.TIMESTAMP_ASC:
            query_parts.append(" ORDER BY price_timestamp ASC")
        elif order_by == OrderCriteria.TIMESTAMP_DESC:
            query_parts.append(" ORDER BY price_timestamp DESC")

        query = "".join(query_parts)
        results = self._fetch_all(query, tuple(params))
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

    def get_instance_types(self, region: Optional[str] = None) -> List[str]:
        if region:
            query = """
                SELECT DISTINCT instance_type FROM instance_locations WHERE region = %s
            """
            args = (region,)
        else:
            query = """
                SELECT DISTINCT instance_type FROM instance_locations
            """
            args = ()

        result = self._fetch_all(query, args)
        return [instance_type[0] for instance_type in result] if result else []

    def get_instances_for_details_insertion(self) -> Dict[str, List[str]]:
        query = """
            INSERT INTO instance_details (instance_type)
            SELECT il.instance_type
            FROM instance_locations il
            LEFT JOIN instance_details id
            ON il.instance_type = id.instance_type
            WHERE id.instance_type IS null
            ON CONFLICT (instance_type) DO NOTHING;
        """
        self._execute_one(query)

        query = """
            SELECT region, instance_type
            FROM (
                SELECT
                    il.instance_type,
                    il.region,
                    ROW_NUMBER() OVER (PARTITION BY il.instance_type ORDER BY CASE WHEN il.region = 'us-east-1' THEN 1 ELSE 2 END) AS rn
                FROM instance_locations il
                WHERE il.instance_type IN (
                    SELECT instance_type
                    FROM instance_details
                    WHERE vcpu IS NULL OR memory IS NULL OR mem_per_vcpu IS NULL OR architectures IS NULL
                )
            ) subquery
            WHERE rn = 1;
        """
        result = self._fetch_all(query)
        if result is None:
            return {}

        incomplete_instance_types = {}
        for region, instance_type in result:
            if region not in incomplete_instance_types:
                incomplete_instance_types[region] = []
            incomplete_instance_types[region].append(instance_type)

        return incomplete_instance_types

    def get_instance_types_for_benchmarks(self) -> List[str]:
        query = """
            SELECT instance_type
            FROM instance_details
            WHERE single_core IS NULL OR multi_core IS NULL;
        """
        result = self._fetch_all(query)
        return [instance_type[0] for instance_type in result] if result else []

    def get_on_demand_price(
        self, region: str, instance_type: str, product_description: str
    ) -> Optional[float]:
        query = """
            SELECT on_demand_price
            FROM on_demand_prices
            WHERE id_instance = (
                SELECT id
                FROM instance_locations
                WHERE region = %s AND instance_type = %s AND product_description = %s
                LIMIT 1
            )
            LIMIT 1;
        """
        result = self._fetch_one(query, (region, instance_type, product_description))
        return result[0] if result else None

    def get_all_eviction_risk(
        self, region: str, instance_type: str, product_description: str
    ) -> Optional[List[Tuple[float, datetime]]]:
        query = """
            SELECT eviction_risk, risk_timestamp
            FROM eviction_risk
            WHERE id_instance = (
                SELECT id
                FROM instance_locations
                WHERE region = %s AND instance_type = %s AND product_description = %s
                LIMIT 1
            )
            ORDER BY risk_timestamp ASC;
        """
        result = self._fetch_all(query, (region, instance_type, product_description))
        return result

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
            VALUES ((SELECT id FROM ins), %s, %s)
            ON CONFLICT (id_instance, price_timestamp) DO NOTHING;
        """
        return self._execute_many(query, spot_array)

    def insert_instance_details(self, instance_details) -> int:
        query = """
            UPDATE instance_details
            SET vcpu = %s, memory = %s, mem_per_vcpu = %s, architectures = %s
            WHERE instance_type = %s;
        """
        args = [
            (
                details["VCpusPerMachine"],
                details["RAMPerMachine"],
                (
                    details["RAMPerMachine"] / details["VCpusPerMachine"]
                    if details["VCpusPerMachine"]
                    else None
                ),
                details["Architectures"],
                instance_type,
            )
            for instance_type, details in instance_details.items()
        ]
        return self._execute_many(query, args)

    def insert_benchmarks(
        self, instance_benchmarks: List[Tuple[float, float, str]]
    ) -> int:
        query = """
            UPDATE instance_details
            SET single_core = %s, multi_core = %s
            WHERE instance_type = %s;
        """
        return self._execute_many(query, instance_benchmarks)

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
            ) VALUES (%s, %s, %s, %s, %s, %s, %s);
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
                exec_finish = NOW(),
                task_status = 'finish'::task_status
            WHERE id = %s;
        """
        self._execute_one(query_task, (task_id,))

    def insert_eviction_risk(
        self, risk: InterruptionDict, risk_timestamp: Optional[datetime] = None
    ) -> Optional[int]:
        if risk_timestamp:
            query = """
                INSERT INTO eviction_risk(id_instance, eviction_risk, risk_timestamp)
                SELECT id, %s, %s FROM instance_locations
                WHERE region = %s AND instance_type = %s AND product_description = %s;
            """
            params = [
                (risk_value, risk_timestamp, region, instance_type, product_description)
                for (
                    region,
                    instance_type,
                    product_description,
                ), risk_value in risk.items()
            ]
        else:
            query = """
                INSERT INTO eviction_risk(id_instance, eviction_risk)
                SELECT id, %s FROM instance_locations
                WHERE region = %s AND instance_type = %s AND product_description = %s;
            """
            params = [
                (risk_value, region, instance_type, product_description)
                for (
                    region,
                    instance_type,
                    product_description,
                ), risk_value in risk.items()
            ]
        return self._execute_many(query, params)
