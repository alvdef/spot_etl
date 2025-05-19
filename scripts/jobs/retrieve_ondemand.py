"""
metrics:
 - num regions
 - num retrieved
 - num inserted
"""

from datetime import datetime, timezone
from typing import Tuple

from aws import AWSInfoRetriever, AWSActionExecutor
from database import SyncSpotStorage, Psycopg2DatabaseManager
from models.aws import CloudwatchKeyValue


def main(
    task_id: str = "",
) -> Tuple[bool, CloudwatchKeyValue]:
    """
    Retrieve spot prices for a given time range and store them in a database.

    Parameters:
    - start_time (datetime or bool): Start time of the time range to retrieve spot prices from. If False, defaults to one hour ago.
    - end_time (datetime or bool): End time of the time range to retrieve spot prices from. If False, defaults to now.

    Returns:
    - str or bool: A string with the number of retrieved spot prices and the time range, or False if an error occurred.
    """
    metrics = {
        "num_regions": 0,
        "num_retrieved": 0,
        "num_inserted": 0,
    }

    print(f"Starting at {datetime.now(tz=timezone.utc)} for {task_id}")
    try:
        Psycopg2DatabaseManager.initialize()
        storage = SyncSpotStorage()
        ec2_info = AWSInfoRetriever()

        regions = ec2_info.regions
        print(f"Got the following regions: {regions}")

        prices = ec2_info.fetch_on_demand_prices(regions)
        num_inserted = storage.insert_on_demand_prices(prices)

        metrics["num_regions"] = len(regions)
        metrics["num_retrieved"] = len(prices)
        metrics["num_inserted"] = num_inserted

        print(
            f"Retrieval finish. {len(regions)} regions -- {len(prices)} prices -- {num_inserted} inserted. "
        )
        return True, metrics

    except Exception as e:
        print(f"Error on main: {e}")
        return False, metrics


def lambda_handler(event, context):
    task_id = event.get("id", "default")

    invoke_time_str = event.get("time", None)
    invoke_time = (
        datetime.strptime(invoke_time_str, "%Y-%m-%dT%H:%M:%SZ")
        if invoke_time_str
        else None
    )

    result, metrics = main(task_id)
    exec = AWSActionExecutor()
    uploaded = exec.put_metrics_data(
        "Spot/RetrieveOnDemand", exec.format_metric_data(metrics, {}, invoke_time)
    )
    if not uploaded:
        raise Exception("An error occurred while uploading metrics")

    if result is False:
        raise Exception("An error occurred while processing the task")

    return result


if __name__ == "__main__":
    if not main():
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
