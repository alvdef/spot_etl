from typing import List, Optional, Tuple
from datetime import datetime


def build_price_query(
    spot: bool,
    ids: Optional[List[int]] = None,
    regions: Optional[List[str]] = None,
    av_zones: Optional[List[str]] = None,
    instance_types: Optional[List[str]] = None,
    product_descriptions: Optional[List[str]] = None,
    prices: Optional[List[float]] = None,
    price_timestamp: Optional[Tuple[datetime, datetime]] = None,
    retrieval_timestamp: Optional[Tuple[datetime, datetime]] = None,
    limit: Optional[int] = None,
    offset: Optional[int] = None,
):
    if spot:
        query = """
            SELECT id, region, av_zone, instance_type, product_description, spot_price, price_timestamp
            AT TIME ZONE 'UTC' AS utc_price_timestamp, retrieval_timestamp AT TIME ZONE 'UTC' AS utc_retrieval_timestamp FROM spot_prices WHERE 1=1
        """
    else:
        query = """
            SELECT * FROM on_demand_prices WHERE 1=1
        """

    params = []
    param_count = 1
    if ids:
        query += f" AND id = ANY(${param_count})"
        params.append(ids)
        param_count += 1

    if regions and regions != [""]:
        query += f" AND region = ANY(${param_count})"
        params.append(regions)
        param_count += 1

    if av_zones and av_zones != [""]:
        query += f" AND av_zone = ANY(${param_count})"
        params.append(av_zones)
        param_count += 1

    if instance_types and instance_types != [""]:
        query += f" AND instance_type = ANY(${param_count})"
        params.append(instance_types)
        param_count += 1

    if product_descriptions and product_descriptions != [""]:
        query += f" AND product_description = ANY(${param_count})"
        params.append(product_descriptions)
        param_count += 1

    if prices and prices != [""]:
        if spot:
            query += f" AND spot_price = ANY(${param_count})"
        else:
            query += f" AND on_demand_price = ANY(${param_count})"
        params.append(prices)
        param_count += 1

    if price_timestamp and price_timestamp != ("", ""):
        start_time, end_time = price_timestamp
        if start_time:
            query += f" AND price_timestamp >= ${param_count} AT TIME ZONE 'UTC'"
            params.append(start_time)
            param_count += 1
        if end_time:
            query += f" AND price_timestamp < ${param_count} AT TIME ZONE 'UTC'"
            params.append(end_time)
            param_count += 1

    if retrieval_timestamp and retrieval_timestamp != ("", ""):
        start_time, end_time = retrieval_timestamp
        if start_time:
            query += f" AND retrieval_timestamp >= ${param_count} AT TIME ZONE 'UTC'"
            params.append(start_time)
            param_count += 1

        if end_time:
            query += f" AND retrieval_timestamp < ${param_count} AT TIME ZONE 'UTC'"
            params.append(end_time)
            param_count += 1

    if limit:
        query += f" LIMIT ${param_count}"
        params.append(limit)
        param_count += 1
    if offset:
        query += f" OFFSET ${param_count}"
        params.append(offset)
        param_count += 1

    return query, params
