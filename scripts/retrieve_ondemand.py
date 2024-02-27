import argparse
import json
from typing import Union
from datetime import datetime, timezone

from data_collection import AWSInfoRetriever
from database import Psycopg2DatabaseManager, SyncSpotStorage
from scripts.script_utils import handle_dates


def retrieval_on_demand(storage, regions: list):
    ec2_reg = AWSInfoRetriever()
    on_demand_prices = ec2_reg.on_demand_prices(regions)
    print(
        f"Retrieved {len(on_demand_prices)} on demand prices. Inserting into database."
    )
    storage.insert_on_demand_prices(on_demand_prices)

    return len(on_demand_prices)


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

        print("Retrieving on demand prices")
        num_prices = retrieval_on_demand(storage, regions)

        print(f"Retrieved {num_prices} on demand prices.")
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

    if result == False:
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
