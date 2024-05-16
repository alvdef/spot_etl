import asyncio
from typing import Dict, List, Optional, Tuple
from collections import defaultdict
from datetime import datetime, timedelta

from ..interfaces import AbstractSpotStorage
from .database_manager import AsyncpgDatabaseManager
from ..utils import build_price_query
from models import InterruptionDict


class AsyncSpotStorage(AbstractSpotStorage):
    async def insert_eviction_risk(self, risk: InterruptionDict) -> Optional[int]:
        query = """
            INSERT INTO eviction_risk(id_instance, eviction_risk)
            SELECT id, $4 FROM instance_locations
            WHERE region = $1 AND instance_type = $2 AND product_description = $3;
        """
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            # Insert into eviction_risk for existing instance_locations
            params = [
                (region, instance_type, product_description, risk_value)
                for (
                    region,
                    instance_type,
                    product_description,
                ), risk_value in risk.items()
            ]
            await connection.executemany(query, params)

        except Exception as e:
            print(f"Error in insert_eviction_risk: {e}")
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    # Getters for prices
    async def get_provision_plan(
        self,
        region: str,
        num_cpus: int,
        num_ram: int,
        ram_per_cpu: int,
        product_description: str,
    ):
        # uses:
        # - price_region_mem_per_vcpu_product_description_idx
        # - price_memory_idx
        # - price_vcpu_idx
        query = """
            SELECT
                region, av_zone, instance_type, product_description,
                spot_price, on_demand_price, eviction_risk, vcpu, memory
            FROM (
                SELECT
                    region, av_zone, instance_type, product_description,
                    spot_price, on_demand_price, eviction_risk, vcpu, memory,
                    RANK() OVER (
                        PARTITION BY region, instance_type, product_description
                        ORDER BY spot_price ASC
                    ) AS rank
                FROM (
                    SELECT
                        p.region, p.av_zone, p.instance_type, p.product_description,
                        p.spot_price, p.on_demand_price, p.eviction_risk, p.vcpu, p.memory,
                        ROW_NUMBER() OVER (
                            PARTITION BY p.region, p.av_zone, p.instance_type, p.product_description
                            ORDER BY p.spot_price_timestamp DESC
                        ) AS rn
                    FROM price p
                    WHERE region = $1
                    and vcpu > 1
                    and vcpu <= $2*2
                    and memory <= $3*2
                    AND mem_per_vcpu = $4
                    AND product_description = $5
                ) AS recent_prices
                WHERE recent_prices.rn = 1
            ) AS ranked_prices
            WHERE ranked_prices.rank = 1;
            """
        args = [region, num_cpus, num_ram, ram_per_cpu, product_description]
        conn = await AsyncpgDatabaseManager.get_connection()
        try:
            return await conn.fetch(query, *args)

        except Exception as e:
            print(f"Error in get_provision_plan: {type(e).__name__}, {e.args}")
            return {}

    async def get_last_spot_price(
        self,
        regions: List[str],
        instance_types: List[str],
        product_description: List[str],
    ):
        # uses:
        # - i_spot_timestamp_prices
        query = """
            SELECT
                region, av_zone, instance_type, product_description,
                spot_price, on_demand_price, eviction_risk, vcpu, memory
            FROM price r
            WHERE r.region = $1
            AND r.instance_type = $2
            AND r.product_description = $3
            ORDER BY r.spot_price_timestamp DESC, r.spot_price ASC
            LIMIT 1;
        """

        async def run_query(query: str, args: list):
            conn = await AsyncpgDatabaseManager.get_connection()
            try:
                res = await conn.fetch(query, *args)
                return res[0]
            except Exception as e:
                print(f"Error in run_query, {args}: {type(e).__name__}, {e.args}")
                raise e
            finally:
                await AsyncpgDatabaseManager.release_connection(conn)

        try:
            tasks = []
            for region in regions:
                for instance_type in instance_types:
                    for product in product_description:
                        args = [region, instance_type, product]
                        task = asyncio.create_task(run_query(query, args))
                        tasks.append(task)

            return await asyncio.gather(*tasks)

        except Exception as e:
            print(f"Error in get_last_spot_price: {type(e).__name__}, {e.args}")
            return {}

    async def get_last_price(self):
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query = "SELECT * FROM price_retrieval ORDER BY retrieval_timestamp DESC LIMIT 1"
            result = await connection.fetch(query)
            if not result:
                return None

            spot_prices = await self.get_spot_prices(ids=[result[0][0]])
            return None if not spot_prices else spot_prices[0]

        except Exception as e:
            print(f"Error in get_last_price: {e}")
            return None
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_spot_prices(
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
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query, params = build_price_query(
                spot=True,
                ids=ids,
                regions=regions,
                av_zones=av_zones,
                instance_types=instance_types,
                product_descriptions=product_descriptions,
                prices=spot_prices,
                price_timestamp=price_timestamp,
                retrieval_timestamp=retrieval_timestamp,
                limit=limit,
                offset=offset,
            )
            result = await connection.fetch(query, *params)
            return result

        except Exception as e:
            print(f"Error in get_spot_prices: {e}")
            return []
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_on_demand_prices(
        self,
        regions: Optional[List[str]] = None,
        instance_types: Optional[List[str]] = None,
        product_descriptions: Optional[List[str]] = None,
        on_demand_prices: Optional[List[float]] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Tuple]:
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query, params = build_price_query(
                spot=False,
                regions=regions,
                instance_types=instance_types,
                product_descriptions=product_descriptions,
                prices=on_demand_prices,
                limit=limit,
                offset=offset,
            )
            result = await connection.fetch(query, *params)
            return result

        except Exception as e:
            print(f"Error in get_on_demand_prices: {e}")
            return []
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_spot_price_curation(self, start: datetime) -> List:
        # start y end son las horas para las que buscamos nuevos precios
        end = start + timedelta(hours=1)

        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query_last_prices = """
                SELECT id, region, av_zone, instance_type, product_description, price_timestamp
                FROM raw_spot_prices WHERE price_timestamp >= $1 AT TIME ZONE 'UTC' AND price_timestamp < $2 AT TIME ZONE 'UTC'
            """

            last_prices = await connection.fetch(
                query_last_prices, start, end
            )  # Fetch the raw spot prices data

            return last_prices

        except Exception as e:
            print(f"Error in get_spot_prices_curation: {e}")
            return []
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_non_existent_prices(
        self, spot: bool, region: Optional[str] = None
    ) -> List:
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query = """
                SELECT region, av_zone, instance_type, product_description
                FROM non_existent_prices WHERE spot = $1
            """
            if region:
                query += " AND region = $2"

            non_existent_prices = await connection.fetch(query, spot, region)
            return non_existent_prices

        except Exception as e:
            print(f"Error in get_non_existent_prices: {e}")
            return []
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    # Getters for attributes
    async def __get_distinct_values(
        self, attribute: str, spot: bool, region: Optional[str] = None
    ):
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query = f"SELECT DISTINCT {attribute} FROM {'raw_spot_prices' if spot else 'on_demand_prices'}"
            if region:
                query += " WHERE region=$1"
                result = await connection.fetch(query, region)
            else:
                result = await connection.fetch(query)

            return [r[0] for r in result]

        except Exception as e:
            print(
                f"Error in get_distinct_values {attribute}, spot={spot}, {region}: {e}"
            )
            return []
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    def get_regions(self, spot: bool):
        return self.__get_distinct_values(attribute="region", spot=spot)

    def get_instance_types(self, spot: bool, region: Optional[str] = None):
        return self.__get_distinct_values(
            attribute="instance_type", spot=spot, region=region
        )

    def get_product_descriptions(self, spot: bool, region: Optional[str] = None):
        return self.__get_distinct_values(
            attribute="product_description", spot=spot, region=region
        )

    def get_av_zones(self, region: str):
        return self.__get_distinct_values(attribute="av_zone", spot=True, region=region)

    async def get_all_av_zones(self) -> Dict[str, List[str]]:
        spot_az = defaultdict(list)
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query = "SELECT DISTINCT region, av_zone FROM raw_spot_prices"
            spot_results = await connection.fetch(query)
            for region, av_zone in spot_results:
                spot_az[region].append(av_zone)

            return dict(spot_az)

        except Exception as e:
            print(f"Error in get_all_av_zones: {e}")
            return {}
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_num_prices(self, spot: bool, region: Optional[str] = None) -> int:
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query = f"SELECT COUNT(*) FROM {'raw_spot_prices' if spot else 'on_demand_prices'}"
            if region:
                query += f" WHERE region='{region}'"

            result = await connection.fetch(query)
            return result[0][0]

        except Exception as e:
            print(f"Error in get_num_prices: {e}")
            return 0
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    # General data
    async def attributes_one_region(self, region: str, spot: bool):
        overview = {
            "num_prices": int,
            "az": [],
            "product_description": [],
            "instance_type": [],
        }
        if spot:
            overview["az"] += await self.get_av_zones(region=region)

        overview["num_prices"] = await self.get_num_prices(spot=spot, region=region)
        overview["product_description"] = await self.get_product_descriptions(
            spot=spot, region=region
        )
        overview["instance_type"] = await self.get_instance_types(
            spot=spot, region=region
        )

        return overview

    async def attributes_all_regions(self, spot: bool):
        try:
            info = defaultdict(dict)
            regions = await self.get_regions(spot=spot)
            for region in regions:
                info[region] = await self.attributes_one_region(region, spot=spot)

            return info

        except Exception as e:
            print(f"Error in overview: {e}")

    async def attributes_general(self, spot: bool):
        try:
            info = {}
            info["regions"] = await self.get_regions(spot=spot)
            info["instance_types"] = await self.get_instance_types(spot=spot)
            info["product_descriptions"] = await self.get_product_descriptions(
                spot=spot
            )
            return info

        except Exception as e:
            print(f"Error in overview: {e}")

    async def overview(self, spot: bool):
        try:
            overview = {
                "num_az": 0,
                "num_regions": 0,
                "num_instance_type": 0,
                "num_product_description": 0,
                "prices": defaultdict(int),
            }

            if spot:
                regions = await self.get_all_av_zones()
                for region, azs in regions.items():
                    overview["num_az"] += len(azs)
                    overview["prices"][region] = await self.get_num_prices(
                        spot=spot, region=region
                    )
            else:
                regions = await self.get_regions(spot=spot)
                for region in regions:
                    overview["prices"][region] = await self.get_num_prices(
                        spot=spot, region=region
                    )

            overview["num_regions"] = len(regions)
            overview["num_instance_type"] = len(
                await self.get_instance_types(spot=spot)
            )
            overview["num_product_description"] = len(
                await self.get_product_descriptions(spot=spot)
            )

            return overview

        except Exception as e:
            print(f"Error in overview: {e}")
