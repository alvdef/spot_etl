import concurrent.futures
import argparse
import os
from datetime import datetime, timedelta
from attr import attributes
from dotenv import load_dotenv
from pandas import date_range
import pytz

from packages.data_collection import aws_data
from packages.database.interfaces import AbstractAppStorage, AbstractSpotStorage
from packages.database.sync.spot_storage import SyncSpot as PostgresClient
from packages.empty_logger.empty_logger import EmptyLogger
from utils import get_logger, complete_data


def infer_missing_spot_prices(
    records: "list[tuple]",
    previous_non_existent: "list[tuple]",
    availability_zones: "list[str]",
    instance_types: "list[str]",
    product_descriptions: "list[str]",
) -> "tuple[set, dict]":
    """ """
    if not records:
        return set(), {"total": 0, "missing": 0}

    # Get the retrieval timestamp and region from the first record.
    # id, region, az, it, os, sp, pt, rt
    retrieval_timestamp = records[0][7]
    region = records[0][1]

    # Create a set of existing tuples from the records
    existing_tuples = {
        (record[1], record[2], record[3], record[4], record[7]) for record in records
    }
    # Create a set of all possible tuples
    all_tuples = {
        (region, availability_zone[-1], instance_type, product_description)
        for instance_type in instance_types
        for product_description in product_descriptions
        for availability_zone in availability_zones
    }
    # aqui filtro (all_tuples)
    filtered_tuples = all_tuples.difference(set(previous_non_existent))
    all_tuples = {
        (tup[0], tup[1], tup[2], tup[3], retrieval_timestamp) for tup in filtered_tuples
    }

    # Get the set of missing tuples by subtracting the existing tuples from the set of all tuples
    missing_tuples = all_tuples - existing_tuples

    stats = {
        "total": len(all_tuples),
        "missing": len(missing_tuples),
    }
    return missing_tuples, stats


def region_retrieval_missing_spot(
    region: str, timestamp: datetime, logger=EmptyLogger()
) -> "tuple[str, list, dict]":
    """ """
    try:
        storage = PostgresClient(logger)
        ec2_reg = aws_data.AWSRegionClient(region, logger)

        records = storage.get_spot_prices(
            regions=[region],
            retrieval_timestamp=(timestamp, timestamp + timedelta(hours=1)),
        )
        logger.info(f"Got {len(records)} spot prices from the database.")
        previous_non_existent = storage.get_non_existent_prices(True, region)

        missing_prices, stats = infer_missing_spot_prices(
            records,
            previous_non_existent,
            ec2_reg.availability_zones,
            ec2_reg.instance_types,
            ec2_reg.product_description,
        )

        logger.info(
            f"Fetching data for {len(missing_prices)} missing tuples for {region}"
        )
        spot_prices = ec2_reg.get_missing_spot_prices(missing_prices, timestamp)

        if spot_prices:
            logger.info(f"Got {len(spot_prices)} missing prices for {region}")
        else:
            logger.info(
                f"No missing prices on {region}. Tuples didn't correspond to a real instance."
            )

        non_existent = []
        for missing_price in missing_prices:
            exists = any(
                missing_price[0:4] == spot_price[0:4] for spot_price in spot_prices
            )
            if not exists:
                non_existent.append(missing_price[0:4])

        stats = {
            "region": region,
            "num_combinations": stats["total"],  # num posibles combinaciones de tuplas
            "num_missing": len(missing_prices)
            if missing_prices
            else 0,  # num combinaciones que faltan en la bbdd
            "num_retrieved": len(spot_prices)
            if spot_prices
            else 0,  # num precios recogidos de los missing_prices
            "num_non_existent": len(non_existent)
            if non_existent
            else 0,  # num precios construidos, pero que no existen (no existe ese so para esa instancia, etc)
        }
        logger.info(stats)
        return region, spot_prices, non_existent, stats

    except Exception as e:
        logger.error(
            f"Error in region_retrieval_missing_spot ({region}): {e}", exc_info=True
        )
        return (
            region,
            [],
            [],
            {
                "region": region,
                "num_combinations": 0,
                "num_missing": 0,
                "num_prices": 0,
                "num_non_existent": 0,
            },
        )


def main(
    task_id: str,
    start_time: datetime or bool,
    end_time: datetime or bool,
    on_demand: bool = False,
    storage: AbstractSpotStorage = None,
) -> str or bool:
    """ """
    logger = get_logger(__name__, task_id)
    logger.info(f"Starting execution at {datetime.now()} for {task_id}")

    if not start_time and not end_time:
        start_time = datetime.now().replace(
            minute=0, second=0, microsecond=0
        ) - timedelta(hours=2)
        end_time = datetime.now().replace(
            minute=0, second=0, microsecond=0
        ) - timedelta(hours=1)
    elif start_time and end_time:
        start_time = start_time.replace(minute=0, second=0, microsecond=0)
        end_time = end_time.replace(minute=0, second=0, microsecond=0)

    if not storage:
        storage = PostgresClient(logger)

    try:
        msg = ""
        if on_demand:
            regions = storage.get_distinct_values(attribute="region", spot=False)
            logger.info(f"Got the following on demand regions: {regions}")
            raise Exception("On demand completer not implemented.")

        else:
            regions = storage.get_distinct_values(attribute="region", spot=True)
            logger.info(f"Got the following spot regions: {regions}")

            load_dotenv()
            tz = pytz.timezone(str(os.getenv("TIMEZONE")))
            start_time = tz.localize(start_time)
            # TODO: Error on main: 'bool' object has no attribute 'tzinfo'
            end_time = tz.localize(end_time)
            logger.info(f"Completing spot prices from {start_time} to {end_time}")

            new_prices = 0
            non_existent_prices = 0
            with concurrent.futures.ThreadPoolExecutor() as exec:
                futures = [
                    exec.submit(
                        region_retrieval_missing_spot, region, start_time, logger
                    )
                    for region in regions
                ]

            for future in concurrent.futures.as_completed(futures):
                region, spot_prices, non_existent, stats = future.result()
                logger.info(f"Got spot and missing prices from {region}")
                new_prices += storage.insert_spot_prices(region, spot_prices)
                non_existent_prices += storage.insert_non_existent_prices(
                    region, non_existent, True
                )
                storage.insert_control_log(task_id, region, stats, start_time)  # TODO

            logger.info(f"Retrieved {new_prices} missing prices ({start_time})")
            total_prices = 0
            if new_prices != 0:
                total_prices = complete_data(storage, start_time, end_time, logger)

                # for timestamp in date_range(start=start_time, end=end_time, freq='H'):
                #     timestamp = timestamp.astimezone(pytz.utc)
                #     logger.info(f"Completing data for {timestamp}")
                #     num_new = complete_data(storage, timestamp, logger)
                #     # si todos los precios tenian asignado el retrieval, no insertara nada. cuando eso pase
                #     # no tiene sentido seguir actualizando los precios
                #     if num_new == 0:
                #         break
                #     else:
                #         total_prices += num_new

            msg = (
                f"For {len(regions)} regions, retrieved {new_prices} missing prices ({start_time}). "
                f"Registered {non_existent_prices} non existent prices. Added retrieval timestamp to {total_prices} prices."
            )

        logger.info(msg)
        return msg

    except Exception as e:
        logger.error(f"Error on main: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    logger = get_logger(__name__)
    logger.info(f"Starting execution at {datetime.now()}")

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-s",
        "--start",
        type=str,
        help="start time in format YYYY-MM-DD-HH. Required if -e (--end) is used.",
    )
    parser.add_argument(
        "-e", "--end", type=str, help="end time in format YYYY-MM-DD-HH"
    )
    parser.add_argument(
        "-l", "--local", type=str, help="check local storage instead of database"
    )
    parser.add_argument(
        "-od",
        "--ondemand",
        type=bool,
        default=False,
        help="retreives on demand prices instead",
    )
    args = parser.parse_args()

    # if args.local:
    #     storage = local.LocalStorage(args.local, logger)
    # else:
    storage = PostgresClient(logger)

    if not args.start and args.end:
        logger.error("Start time must be provided if end time is provided")
        exit(1)

    start_time, end_time = False, False
    if args.start:
        if not args.end:
            args.end = datetime.now()

        start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")
        end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")

    if not main(start_time, end_time, args.ondemand, storage):
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
