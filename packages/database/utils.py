def build_spot_price_query(
    ids=None,
    regions=None,
    av_zones=None,
    instance_types=None,
    product_descriptions=None,
    spot_prices=None,
    price_timestamp=None,
    retrieval_timestamp=None,
    limit=None,
    offset=None,
):
    query = """
        SELECT id, region, av_zone, instance_type, product_description, spot_price, price_timestamp
        AT TIME ZONE 'UTC' AS utc_price_timestamp, retrieval_timestamp AT TIME ZONE 'UTC' AS utc_retrieval_timestamp FROM spot_prices WHERE 1=1
    """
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
            [f"'{product_description}'" for product_description in product_descriptions]
        )
        query += f" AND product_description IN ({product_descriptions_str})"

    if spot_prices and spot_prices != [""]:
        prices_str = ",".join([str(spot_price) for spot_price in spot_prices])
        query += f" AND spot_price IN ({prices_str})"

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
            query += f" AND retrieval_timestamp >= '{start_time}' AT TIME ZONE 'UTC'"
        if end_time:
            query += f" AND retrieval_timestamp < '{end_time}' AT TIME ZONE 'UTC'"
        if not start_time and end_time:
            raise Exception("retrieval_timestamp end provided without start")

    if limit:
        query += f" LIMIT {limit}"
    if offset:
        query += f" OFFSET {offset}"

    return query


def build_on_demand_price_query(
    region=None,
    instance_type=None,
    product_description=None,
    on_demand_price=None,
    limit=None,
    offset=None,
):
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

    return query
