"""
metrics:
 - num_regions
 > num retrieved (per region)
 > num inserted (per region)
 * two metrics per region, retrieved and inserted. has task_id and region as a dimension
"""

from collections import defaultdict
from typing import Dict, Tuple, Union
import concurrent.futures
from datetime import datetime, timezone
from aws import AWSInfoRetriever
from aws.action_executor import AWSActionExecutor
from database import Psycopg2DatabaseManager, SyncSpotStorage
from scripts.script_utils import handle_dates, date_range
from models import CloudwatchKeyValue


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
        num_retrieved, num_inserted = 0, 0
        for hour in date_range(start=start_time, end=end_time):
            spot_prices_hour = ec2_reg.get_spot_prices_hour(hour)
            num_retrieved += len(spot_prices_hour)
            inserted_prices = storage.insert_spot_prices(region, spot_prices_hour)
            num_inserted += inserted_prices
            print(
                f"{hour.strftime('%Y-%m-%d %H:%M:%S')}   {region:<15} -- {inserted_prices:>3} inserted. {len(spot_prices_hour):>3} retrieved."
            )

        stats = {
            "region": region,
            "num_retrieved": num_retrieved,
            "num_inserted": num_inserted,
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
) -> Tuple[bool, CloudwatchKeyValue, str]:
    """
    Retrieve spot prices for a given time range and store them in a database.

    Parameters:
    - start (datetime or bool): Start time of the time range to retrieve spot prices from. If False, defaults to one hour ago.
    - end (datetime or bool): End time of the time range to retrieve spot prices from. If False, defaults to now.

    Returns:
    - str or bool: A string with the number of retrieved spot prices and the time range, or False if an error occurred.
    """
    metrics: CloudwatchKeyValue = defaultdict(int)
    task_id = ""

    try:
        Psycopg2DatabaseManager.initialize()
        storage = SyncSpotStorage()
        task_id = (
            storage.insert_new_task(task="retrieval", task_id=id)
            if id
            else storage.insert_new_task(task="retrieval")
        )
        if not task_id:
            print("Error creating task")
            return False, metrics, ""
    except Exception as e:
        print(f"Error on creating the task: {e}")
        return False, metrics, ""

    try:
        print(f"Starting at {datetime.now(tz=timezone.utc)} for {task_id}")

        if start is False:
            last_retrieval = storage.get_last_retrieval_timestamp()
            start = last_retrieval if last_retrieval else False

        start_time, end_time = handle_dates(start, end)

        if start_time >= end_time:
            print("Start time is greater than end time")
            return False, metrics, task_id
        ec2_info = AWSInfoRetriever()

        regions = ec2_info.regions
        print(f"Got the following regions: {regions}")
        print(f"Spot prices {start_time} - {end_time}")

        with concurrent.futures.ThreadPoolExecutor() as exec:
            futures = [
                exec.submit(region_retrieval_spot, region, start_time, end_time)
                for region in regions
            ]

        for future in concurrent.futures.as_completed(futures):
            reg_stats = future.result()
            metrics[f"{reg_stats["region"]}_retrieved"] += reg_stats["num_retrieved"]  # type: ignore
            metrics[f"{reg_stats["region"]}_inserted"] += reg_stats["num_inserted"]  # type: ignore
            storage.insert_retrieval_log(task_id, reg_stats, start_time, end_time)

        num_retrieved = sum([metrics[f"{region}_retrieved"] for region in regions])
        num_inserted = sum([metrics[f"{region}_inserted"] for region in regions])
        print(
            f"Retrieval finish. {len(regions)} regions -- {num_retrieved} retrieved -- {num_inserted} inserted -- {start_time} - {end_time}. "
        )
        return True, metrics, task_id
    except Exception as e:
        print(f"Error on main: {e}")
        return False, metrics, task_id


def prepare_metrics(metrics, task_id, invoke_time):
    metrics_def = []

    for key, value in metrics.items():
        region, action = key.rsplit("_", 1)
        metric_data = {action: value}
        dimensions = {"Region": region}
        formatted_metric = AWSActionExecutor().format_metric_data(
            metric_data, dimensions, invoke_time
        )[0]
        metrics_def.append(formatted_metric)

    return metrics_def


def lambda_handler(event, context):
    task_id = event.get("id", "default")
    start = event.get("start_time", False)
    end = event.get("end_time", False)

    invoke_time_str = event.get("time", None)
    invoke_time = (
        datetime.strptime(invoke_time_str, "%Y-%m-%dT%H:%M:%SZ")
        if invoke_time_str
        else None
    )

    start_time = (
        datetime.strptime(start, "%Y-%m-%d-%H").astimezone(timezone.utc)
        if start
        else False
    )
    end_time = (
        datetime.strptime(end, "%Y-%m-%d-%H").astimezone(timezone.utc) if end else False
    )

    result, metrics, task_id = main(start_time, end_time, task_id)

    metrics_def = prepare_metrics(metrics, task_id, invoke_time)
    metrics_def.append(
        AWSActionExecutor().format_metric_data(
            {"num_regions": len(metrics) / 2}, {}, invoke_time
        )[0]
    )
    uploaded = AWSActionExecutor().put_metrics_data("Spot/RetrieveSpot", metrics_def)
    if not uploaded:
        raise Exception("An error occurred while uploading metrics")

    if result is False:
        raise Exception("An error occurred while processing the task")

    return result


if __name__ == "__main__":
    import argparse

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
