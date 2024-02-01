import json
from typing import Any, Dict, Optional, Tuple, Union
import concurrent.futures
from logging import Logger
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
from pandas import date_range
import pytz

from packages.data_collection import AWSInfoRetriever
from packages.database import (
    AbstractSpotStorage,
    Psycopg2DatabaseManager,
    SyncSpotStorage,
)
from packages.utils import EmptyLogger, get_logger


def retrieval_on_demand(storage, regions: list, logger):
    ec2_reg = AWSInfoRetriever(logger=logger)
    on_demand_prices = ec2_reg.on_demand_prices(regions, logger)
    logger.info(
        f"Retrieved {len(on_demand_prices)} on demand prices. Inserting into database."
    )
    storage.insert_on_demand_prices(on_demand_prices)

    return len(on_demand_prices)


def region_retrieval_spot(
    region: str,
    start_time: datetime,
    end_time: datetime,
    logger: Logger = EmptyLogger(),
) -> Tuple[str, Dict[str, Any]]:
    """
    Retrieves spot prices for a given region and time range.

    Parameters:
    - region (str): The AWS region to retrieve spot prices for.
    - start_time (datetime): The start time of the time range to retrieve spot prices for.
    - end_time (datetime): The end time of the time range to retrieve spot prices for.
    - logger (Optional): An optional logger object to log errors to. Defaults to empty_logger.EmptyLogger().

    Returns:
        A tuple containing the region name, a list of spot prices, and a dictionary of statistics.
    """
    try:
        ec2_reg = AWSInfoRetriever(region, logger)
        storage = SyncSpotStorage(logger)
        num_prices = 0
        for hour in date_range(start=start_time, end=end_time, freq="H"):
            get_spot_prices_hour, num = ec2_reg.get_spot_prices_hour(hour)
            num_prices += num
            storage.insert_spot_prices(region, get_spot_prices_hour)

        stats = {
            "region": region,
            "num_prices": num_prices,
            "num_az": len(ec2_reg.availability_zones),
            "num_it": len(ec2_reg.instance_types),
        }

        return region, stats

    except Exception as e:
        logger.error(f"Error in region_retrieval ({region}): {e}", exc_info=True)
        return region, {"region": region, "num_prices": 0, "num_az": 0, "num_it": 0}


def main(
    task_id: str,
    start_time: Union[datetime, bool],
    end_time: Union[datetime, bool],
    on_demand: bool = False,
    storage: Optional[AbstractSpotStorage] = None,
) -> str or bool:
    """
    Retrieve spot prices for a given time range and store them in a database.

    Parameters:
    - start_time (datetime or bool): Start time of the time range to retrieve spot prices from. If False, defaults to one hour ago.
    - end_time (datetime or bool): End time of the time range to retrieve spot prices from. If False, defaults to now.
    - storage (Storage): Storage object to store the retrieved spot prices. If None, defaults to a SyncSpotStorage object.

    Returns:
    - str or bool: A string with the number of retrieved spot prices and the time range, or False if an error occurred.
    """
    logger = get_logger()
    logger.info(f"Starting execution at {datetime.now()} for {task_id}")

    if isinstance(start_time, bool):
        start_time = datetime.now().replace(
            minute=0, second=0, microsecond=0
        ) - timedelta(hours=2)

    if isinstance(end_time, bool):
        end_time = datetime.now().replace(
            minute=0, second=0, microsecond=0
        ) - timedelta(hours=1)

    if start_time and isinstance(start_time, datetime):
        start_time = start_time.replace(minute=0, second=0, microsecond=0)

    if end_time and isinstance(end_time, datetime):
        end_time = end_time.replace(minute=0, second=0, microsecond=0)

    if not storage:
        storage = SyncSpotStorage(logger=logger)

    try:
        Psycopg2DatabaseManager.initialize()
        ec2_info = AWSInfoRetriever(logger=logger)
        regions = ec2_info.get_regions()
        logger.info(f"Got the following regions: {regions}")

        msg = ""
        if on_demand:
            logger.info("Retrieving on demand prices")
            num_prices = retrieval_on_demand(storage, regions, logger)
            msg = f"Retrieved {num_prices} on demand prices."

        else:
            load_dotenv()
            tz = pytz.timezone(str(os.getenv("TIMEZONE")))
            start_time = tz.localize(start_time)
            end_time = tz.localize(end_time)
            logger.info(f"Retrieving spot prices from {start_time} to {end_time}")

            new_prices = 0
            with concurrent.futures.ThreadPoolExecutor() as exec:
                futures = [
                    exec.submit(
                        region_retrieval_spot, region, start_time, end_time, logger
                    )
                    for region in regions
                ]

            for future in concurrent.futures.as_completed(futures):
                region, reg_stats = future.result()
                new_prices += reg_stats["num_prices"]
                storage.insert_retrieval_log(task_id, reg_stats, start_time, end_time)

            msg = f"For {len(regions)} regions, retrieved {new_prices} prices from {start_time} to {end_time}. "

        logger.info(msg)
        return msg

    except Exception as e:
        logger.error(f"Error on main: {e}", exc_info=True)
        return "Error on main"


def lambda_handler(event, context):
    task_id = context.aws_request_id
    start_time = event.get("start_time", False)
    end_time = event.get("end_time", False)
    on_demand = event.get("on_demand", False)

    result = main(task_id, start_time, end_time, on_demand)

    if result == "Error on main":
        return {
            "statusCode": 500,
            "body": json.dumps("An error occurred while processing the task"),
        }
    else:
        return {"statusCode": 200, "body": json.dumps(result)}
