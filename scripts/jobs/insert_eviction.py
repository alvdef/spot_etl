"""
metrics:
 - num regions
 - num prices
 - num inserted (includes duplicates for azs)
"""

from datetime import datetime, timezone
from typing import Optional, Tuple
import requests

from database import SyncSpotStorage, Psycopg2DatabaseManager
from models.index import InterruptionResponse, InterruptionDict
from aws import AWSActionExecutor
from models import CloudwatchKeyValue

URL_INTERRUPTIONS = "https://spot-bid-advisor.s3.amazonaws.com/spot-advisor-data.json"


def process_data(data: InterruptionResponse) -> InterruptionDict:
    data_dict = {}
    for region, region_data in data.items():
        for product_description, product_data in region_data.items():
            for instance_type, instance_data in product_data.items():
                pd = "Linux/UNIX" if product_description == "Linux" else "Windows"
                key = (region, instance_type, pd)
                data_dict[key] = instance_data["r"]

    return data_dict


def get_ec2_spot_interruption() -> Optional[InterruptionResponse]:
    try:
        response = requests.get(url=URL_INTERRUPTIONS)
        spot_advisor = response.json()["spot_advisor"]
    except requests.exceptions.ConnectionError:
        return

    return spot_advisor


def main() -> Tuple[bool, CloudwatchKeyValue]:
    metrics = {
        "num_regions": 0,
        "num_prices": 0,
        "num_inserted": 0,
    }

    print(f"Starting at {datetime.now(tz=timezone.utc)}")
    try:
        data = get_ec2_spot_interruption()
        print("Data retrieved")
        if not data:
            print("Failed to get spot advisor data")
            return False, metrics

        data_dict = process_data(data)
        num_entries = len(data_dict)
        print(f"Data processed. Got {num_entries} entries.")

        Psycopg2DatabaseManager.initialize()
        storage = SyncSpotStorage()
        num_inserted = storage.insert_eviction_risk(data_dict)
        print(f"Inserted {num_inserted} entries")

        metrics["num_regions"] = len(data)
        metrics["num_prices"] = num_entries
        metrics["num_inserted"] = num_inserted or 0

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

    result, metrics = main()
    exec = AWSActionExecutor()
    uploaded = exec.put_metrics_data(
        "Spot/InsertEviction", exec.format_metric_data(metrics, {}, invoke_time)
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
