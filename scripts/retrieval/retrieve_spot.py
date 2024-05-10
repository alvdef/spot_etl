import argparse
import json
from typing import Dict, Union
import concurrent.futures
from datetime import datetime, timezone

from aws import AWSInfoRetriever
from database import Psycopg2DatabaseManager, SyncSpotStorage
from scripts.script_utils import handle_dates, date_range


def region_retrieval_spot(
    region: str, start_time: datetime, end_time: datetime
) -> Dict[str, Union[str, int]]:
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
        for hour in date_range(start=start_time, end=end_time):
            get_spot_prices_hour = ec2_reg.get_spot_prices_hour(hour)
            num_prices += len(get_spot_prices_hour)
            inserted_prices = storage.insert_spot_prices(region, get_spot_prices_hour)
            print(
                f"{hour.strftime('%Y-%m-%d %H:%M:%S')}   {region:<15} -- {inserted_prices:>3} inserted. {len(get_spot_prices_hour):>3} retrieved."
            )

        stats = {
            "region": region,
            "num_prices": num_prices,
            "num_az": len(ec2_reg.availability_zones),
            "num_it": len(ec2_reg.instance_types),
        }
        return stats

    except Exception as e:
        print(f"Error in region_retrieval ({region}): {e}")
        raise e


def main(
    start: Union[datetime, bool],
    end: Union[datetime, bool],
    id: str = "",
) -> bool:
    """
    Retrieve spot prices for a given time range and store them in a database.

    Parameters:
    - start (datetime or bool): Start time of the time range to retrieve spot prices from. If False, defaults to one hour ago.
    - end (datetime or bool): End time of the time range to retrieve spot prices from. If False, defaults to now.

    Returns:
    - str or bool: A string with the number of retrieved spot prices and the time range, or False if an error occurred.
    """
    try:
        Psycopg2DatabaseManager.initialize()
        storage = SyncSpotStorage()
        task_id = (
            storage.insert_new_task(task="retrieval", task_id=id)
            if id != ""
            else storage.insert_new_task(task="retrieval")
        )
        if not task_id:
            print("Error creating task")
            return False
        print(task_id)

        print(f"Starting at {datetime.now(tz=timezone.utc)} for {task_id}")

        if start is None:
            last_retrieval = storage.get_last_retrieval_timestamp()
            start = last_retrieval if last_retrieval else False

        start_time, end_time = handle_dates(start, end)

        if start_time >= end_time:
            print("Start time is greater than end time")
            return False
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

        for future in concurrent.futures.as_completed(futures):
            reg_stats = future.result()
            new_prices += reg_stats["num_prices"]  # type: ignore
            storage.insert_retrieval_log(task_id, reg_stats, start_time, end_time)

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

    start_time = (
        datetime.strptime(start, "%Y-%m-%d-%H").astimezone(timezone.utc)
        if start
        else False
    )
    end_time = (
        datetime.strptime(end, "%Y-%m-%d-%H").astimezone(timezone.utc) if end else False
    )

    result = main(start_time, end_time, task_id)

    if result is True:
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
