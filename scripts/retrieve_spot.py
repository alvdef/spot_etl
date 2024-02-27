import argparse
import json
from typing import Any, Dict, Tuple, Union
import concurrent.futures
from datetime import datetime, timezone
from pandas import date_range

from data_collection import AWSInfoRetriever
from database import Psycopg2DatabaseManager, SyncSpotStorage
from scripts.script_utils import handle_dates


def region_retrieval_spot(
    region: str, start_time: datetime, end_time: datetime
) -> Tuple[str, Dict[str, Any]]:
    """
    Retrieves spot prices for a given region and time range.

    Parameters:
    - region (str): The AWS region to retrieve spot prices for.
    - start_time (datetime): The start time of the time range to retrieve spot prices for.
    - end_time (datetime): The end time of the time range to retrieve spot prices for.
    -  (Optional): An optional  object to log errors to. Defaults to empty_logger.EmptyLogger().

    Returns:
        A tuple containing the region name, a list of spot prices, and a dictionary of statistics.
    """
    try:
        ec2_reg = AWSInfoRetriever(region)
        storage = SyncSpotStorage()
        num_prices = 0
        for hour in date_range(start=start_time, end=end_time, freq="h"):
            get_spot_prices_hour, num = ec2_reg.get_spot_prices_hour(hour)
            num_prices += num
            inserted_prices = storage.insert_spot_prices(region, get_spot_prices_hour)
            print(f"{region} -- {inserted_prices} inserted. {num_prices} retrieved.")

        stats = {
            "region": region,
            "num_prices": num_prices,
            "num_az": len(ec2_reg.availability_zones),
            "num_it": len(ec2_reg.instance_types),
        }

        return region, stats

    except Exception as e:
        print(f"Error in region_retrieval ({region}): {e}")
        return region, {"region": region, "num_prices": 0, "num_az": 0, "num_it": 0}


def main(
    start_time: Union[datetime, bool],
    end_time: Union[datetime, bool],
    task_id: str = "",
) -> str:
    """
    Retrieve spot prices for a given time range and store them in a database.

    Parameters:
    - start_time (datetime or bool): Start time of the time range to retrieve spot prices from. If False, defaults to one hour ago.
    - end_time (datetime or bool): End time of the time range to retrieve spot prices from. If False, defaults to now.

    Returns:
    - str or bool: A string with the number of retrieved spot prices and the time range, or False if an error occurred.
    """

    print(f"Starting at {datetime.now(tz=timezone.utc)} for {task_id}")
    start_time, end_time = handle_dates(start_time, end_time)

    if start_time >= end_time:
        print("Start time is greater than end time")
        return False

    try:
        Psycopg2DatabaseManager.initialize()
        storage = SyncSpotStorage()
        ec2_info = AWSInfoRetriever()

        regions = ec2_info.regions
        print(f"Got the following regions: {regions}")
        print(f"Spot prices {start_time} - {end_time}")

        new_prices = 0
        with concurrent.futures.ThreadPoolExecutor() as exec:
            futures = [
                exec.submit(region_retrieval_spot, region, start_time, end_time)
                for region in regions
            ]

        no_prices, got_prices = [], []
        for future in concurrent.futures.as_completed(futures):
            region, reg_stats = future.result()
            new_prices += reg_stats["num_prices"]
            if reg_stats["num_prices"] == 0:
                no_prices.append(region)
            else:
                got_prices.append(region)
            storage.insert_retrieval_log(task_id, reg_stats, start_time, end_time)

            print(f"No prices {no_prices}")

        print(
            f"Retrieval finish. {len(regions)} regions -- {new_prices} prices -- {start_time} - {end_time}. "
        )
        return True

    except Exception as e:
        print(f"Error on main: {e}")
        return False


def lambda_handler(event, context):
    task_id = event.get("id", "default")
    start = event.get("start_time", False)
    end = event.get("end_time", False)
    on_demand = event.get("on_demand", False)

    start_time = (
        datetime.strptime(start, "%Y-%m-%d-%H").astimezone(timezone.utc)
        if start
        else False
    )
    end_time = (
        datetime.strptime(end, "%Y-%m-%d-%H").astimezone(timezone.utc) if end else False
    )

    result = main(task_id, start_time, end_time, on_demand)

    if result == True:
        return {
            "statusCode": 500,
            "body": json.dumps("An error occurred while processing the task"),
        }
    else:
        return {"statusCode": 200, "body": json.dumps(result)}


if __name__ == "__main__":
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
    args = parser.parse_args()

    if not args.start and args.end:
        exit(1)

    start_time, end_time = False, False
    if args.start:
        if not args.end:
            end_time = datetime.now(tz=timezone.utc)
        else:
            end_time = datetime.strptime(args.end, "%Y-%m-%d-%H").astimezone(
                timezone.utc
            )

        start_time = datetime.strptime(args.start, "%Y-%m-%d-%H").astimezone(
            timezone.utc
        )

    if not main(start_time, end_time):
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
