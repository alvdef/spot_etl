from collections import defaultdict
from datetime import datetime, timedelta

from packages.database.interfaces import AbstractSpotStorage
from packages.database.asyncr.database_manager import AsyncpgDatabaseManager
from packages.database.utils import build_on_demand_price_query, build_spot_price_query
from packages.empty_logger.empty_logger import EmptyLogger


class AsyncSpot(AbstractSpotStorage):
    def __init__(self, logger=EmptyLogger()) -> None:
        self.log = logger

    async def get_last_price(self):
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query = f"SELECT * FROM price_retrieval ORDER BY retrieval_timestamp DESC LIMIT 1"
            result = await connection.fetch(query)
            if not result:
                return None

            spot_prices = await self.get_spot_prices(ids=[result[0][0]])
            return None if not spot_prices else spot_prices[0]

        except Exception as e:
            self.log.error(f"Error in get_last_price: {e}")
            return None
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_spot_prices(
        self,
        ids: "list[int]" = None,
        regions: "list[str]" = None,
        av_zones: "list[str]" = None,
        instance_types: "list[str]" = None,
        product_descriptions: "list[str]" = None,
        spot_prices: "list[float]" = None,
        price_timestamp: "tuple[datetime, datetime]" = None,
        retrieval_timestamp: "tuple[datetime, datetime]" = None,
        limit: int = None,
        offset: int = None,
    ) -> "list[tuple]":
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query = build_spot_price_query(
                ids,
                regions,
                av_zones,
                instance_types,
                product_descriptions,
                spot_prices,
                price_timestamp,
                retrieval_timestamp,
                limit,
                offset,
            )
            result = await connection.fetch(query)
            return result

        except Exception as e:
            self.log.error(f"Error in get_spot_prices: {e}")
            return []
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_on_demand_prices(
        self,
        region: str = None,
        instance_type: str = None,
        product_description: str = None,
        on_demand_price: float = None,
        limit: int = None,
        offset: int = None,
    ) -> "list[tuple]":
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query = build_on_demand_price_query(
                region,
                instance_type,
                product_description,
                on_demand_price,
                limit,
                offset,
            )
            result = await connection.fetch(query)
            return result

        except Exception as e:
            self.log.error(f"Error in get_on_demand_prices: {e}")
            return []
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_spot_price_curation(self, start: datetime) -> "tuple[list, list]":
        # start y end son las horas para las que buscamos nuevos precios
        end = start + timedelta(hours=1)

        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query_last_prices = """
                SELECT id, region, av_zone, instance_type, product_description
                FROM raw_spot_prices WHERE price_timestamp >= $1 AT TIME ZONE 'UTC' AND price_timestamp < $2 AT TIME ZONE 'UTC'
            """

            last_prices = await connection.fetch(
                query_last_prices, start, end
            )  # Fetch the raw spot prices data

            return last_prices

        except Exception as e:
            self.log.error(f"Error in get_spot_prices_curation: {e}")
            return [], []
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_non_existent_prices(self, spot: bool, region: str = None):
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
            self.log.error(f"Error in get_non_existent_prices: {e}")
            return []
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    ############################# Getters for attributes #############################
    async def get_distinct_values(self, attribute: str, spot: bool, region: str = None):
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query = f"SELECT DISTINCT {attribute} FROM {'raw_spot_prices' if spot else 'on_demand_prices'}"
            if region:
                query += " WHERE region=$1"

            result = await connection.fetch(query, region)
            return [r[0] for r in result]

        except Exception as e:
            self.log.error(f"Error in get_distinct_values: {e}")
            return []
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    async def get_regions(self, spot: bool = None) -> list[str]:
        return await self.get_distinct_values(attribute="region", spot=spot)

    async def get_instance_types(self, spot: bool = None, region: str = None) -> list[str]:
        return await self.get_distinct_values(attribute="instance_type", spot=spot, region=region)

    async def get_product_descriptions(self, spot: bool = None, region: str = None) -> list[str]:
        return await self.get_distinct_values(attribute="product_description", spot=spot, region=region)

    async def get_av_zones(self, spot: bool = None, region: str = None) -> list[str]:
        if region:
            return await self.get_distinct_values(attribute="av_zone", spot=spot, region=region)
        else:
            spot_az = defaultdict(list)
            connection = await AsyncpgDatabaseManager.get_connection()
            try:
                query = "SELECT DISTINCT region, av_zone FROM raw_spot_prices WHERE region=$1"

                spot_results = await connection.fetch(query, region)
                for region, av_zone in spot_results:
                    spot_az[region].append(av_zone)
                spot_az = dict(spot_az)
                return spot_az

            except Exception as e:
                self.log.error(f"Error in get_av_zones (region={region}): {e}")
            finally:
                await AsyncpgDatabaseManager.release_connection(connection)

    async def get_num_prices(self, spot: bool, region: str = None):
        connection = await AsyncpgDatabaseManager.get_connection()
        try:
            query = f"SELECT COUNT(*) FROM {'raw_spot_prices' if spot else 'on_demand_prices'}"
            if region:
                query += f" WHERE region='{region}'"

            result = await connection.fetch(query)
            return result[0][0]

        except Exception as e:
            self.log.error(f"Error in get_num_prices: {e}")
            return 0
        finally:
            await AsyncpgDatabaseManager.release_connection(connection)

    ############################# General data #############################
    async def attributes_one_region(self, region: str, spot: bool):
        overview = {
            "num_prices": int,
            "az": [],
            "product_description": [],
            "instance_type": [],
        }
        if spot:
            overview["az"] += self.get_av_zones(spot=spot, region=region)

        overview["num_prices"] = await self.get_num_prices(spot=spot, region=region)
        overview["product_description"] = await self.get_product_descriptions(
            spot=spot, region=region
        )
        overview["instance_type"] = await self.get_instance_types(
            spot=spot, region=region
        )

        return region, overview

    async def attributes_all_regions(self, spot: bool):
        try:
            info = defaultdict(dict)
            regions = self.get_regions(spot=spot)
            for region in regions:
                info[region] = await self.attributes_one_region(region, spot=spot)

            return info

        except Exception as e:
            self.log.error(f"Error in overview: {e}")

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
            self.log.error(f"Error in overview: {e}")

    async def overview(self, spot: bool):
        try:
            overview = defaultdict(dict)
            overview["num_az"] = 0
            regions = await self.get_av_zones() if spot else await self.get_regions()

            overview["num_regions"] = len(regions)
            overview["num_instance_type"] = len(
                await self.get_instance_types(spot=spot)
            )
            overview["num_product_description"] = len(
                await self.get_product_descriptions(spot=spot)
            )
            if spot:
                for region, azs in regions.items():
                    overview["num_az"] += len(azs)
                    overview["prices"][region] = await self.get_num_prices(
                        spot=spot, region=region
                    )
            else:
                for region in regions:
                    overview["prices"][region] = await self.get_num_prices(
                        spot=spot, region=region
                    )
            return overview

        except Exception as e:
            self.log.error(f"Error in overview: {e}", exc_info=True)
