import json
from datetime import datetime, timezone

from aws import AWSInfoRetriever
from database import SyncSpotStorage, Psycopg2DatabaseManager


def main(
    task_id: str = "",
) -> bool:
    """
    Retrieve spot prices for a given time range and store them in a database.

    Parameters:
    - start_time (datetime or bool): Start time of the time range to retrieve spot prices from. If False, defaults to one hour ago.
    - end_time (datetime or bool): End time of the time range to retrieve spot prices from. If False, defaults to now.

    Returns:
    - str or bool: A string with the number of retrieved spot prices and the time range, or False if an error occurred.
    """

    print(f"Starting at {datetime.now(tz=timezone.utc)} for {task_id}")
    try:
        Psycopg2DatabaseManager.initialize()
        storage = SyncSpotStorage()
        ec2_info = AWSInfoRetriever()

        regions = ec2_info.regions
        print(f"Got the following regions: {regions}")

        prices = ec2_info.fetch_on_demand_prices(regions)
        num_inserted = storage.insert_on_demand_prices(prices)

        print(
            f"Retrieval finish. {len(regions)} regions -- {len(prices)} prices -- {num_inserted} inserted. "
        )
        return True

    except Exception as e:
        print(f"Error on main: {e}")
        return False


def lambda_handler(event, context):
    task_id = event.get("id", "default")

    result = main(task_id)

    if result is False:
        return {
            "statusCode": 500,
            "body": json.dumps("An error occurred while processing the task"),
        }
    else:
        return {"statusCode": 200, "body": json.dumps(result)}


if __name__ == "__main__":
    if not main():
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
