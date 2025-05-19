import csv
import yaml
import logging
from typing import Optional, List, Tuple
import os
from datetime import datetime, timedelta
import boto3
from botocore.exceptions import TokenRetrievalError
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, as_completed

from aws.action_executor import AWSActionExecutor
from database import Psycopg2DatabaseManager
from database.sync.spot_storage import SyncSpotStorage

# Load environment variables
load_dotenv(dotenv_path="./.env.remote")

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Load configuration
with open("config.yaml", "r") as config_file:
    config = yaml.safe_load(config_file)


START_DATE: datetime = datetime.combine(config["start_date"], datetime.min.time())
END_DATE: datetime = datetime.combine(config["end_date"], datetime.min.time())
REGIONS: List[str] = config["regions"]
QUERY_PRICES: str = config["query_prices"]
QUERY_TODAY_PRICES: str = config["query_allregions_prices"]
COLUMNS_PRICES: List[str] = config["columns_prices"]
QUERY_INSTANCE_INFO: str = config["query_instance_info"]
COLUMNS_INSTANCE_INFO: List[str] = config["columns_instance_info"]

failed_instance_info: List[str] = []
failed_prices: List[Tuple[str, datetime, datetime]] = []

# DATA_DIR = f"data_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
DATA_DIR = "/tmp"
os.makedirs(DATA_DIR, exist_ok=True)
os.chdir(DATA_DIR)

Psycopg2DatabaseManager.initialize()


def date_range(start: datetime, end: datetime) -> List[datetime]:
    """Generate dates from start to end, inclusive."""
    return [start + timedelta(days=7 * i) for i in range((end - start).days // 7 + 1)]


def get_monday(date: datetime) -> datetime:
    """Return the Monday of the week for the given date."""
    return date - timedelta(days=date.weekday())


def create_dataset(
    region: str, start_date: datetime, end_date: datetime
) -> Optional[str]:
    filename = f"prices_{region}_{start_date.date()}_{end_date.date()}.csv"
    try:
        storage = SyncSpotStorage()

        data = storage._fetch_all_columns(QUERY_PRICES, (region, end_date, start_date))
        if not data:
            return None
        with open(filename, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS_PRICES)
            writer.writeheader()
            writer.writerows(data)
        print(f"Data successfully written to {filename}")
        return filename
    except Exception as e:
        print(f"Failed to create {filename}: {e}")
        failed_prices.append((region, start_date, end_date))
        return None


def create_instance_info(region: str) -> Optional[str]:
    filename = f"instance_info_{region}.csv"
    try:
        storage = SyncSpotStorage()

        data = storage._fetch_all_columns(QUERY_INSTANCE_INFO, (region,))
        if not data:
            return None

        with open(filename, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS_INSTANCE_INFO)
            writer.writeheader()
            writer.writerows(data)
        print(f"Data successfully written to {filename}")
        return filename
    except Exception as e:
        print(f"Failed to create {filename}: {e}")
        failed_instance_info.append(region)
        return None


s3_client = boto3.client("s3", region_name="us-east-1")


def upload_s3(bucket: str, key: str, data: bytes) -> None:
    try:
        s3_client.put_object(Body=data, Bucket=bucket, Key=key)
        print(f"Uploaded {key} to S3 bucket {bucket}")
    except TokenRetrievalError as e:
        print(f"Failed to upload {key} to S3: {e}")
        print("SSO token has expired and refresh failed. Exiting.")
        exit(1)

    except Exception as e:
        print(f"Failed to upload {key} to S3: {e}")
        raise


def process_region_prices(
    region: str, start_date: datetime, end_date: datetime, bucket_name: str
) -> None:
    try:
        # Create and upload pricing data
        pricing_filename = create_dataset(region, start_date, end_date)
        if pricing_filename:
            with open(pricing_filename, "rb") as f:
                upload_s3(bucket_name, pricing_filename, f.read())
    except Exception as e:
        print(f"Failed to process prices for region {region}: {e}")
        failed_prices.append((region, start_date, end_date))


def process_region_instance_info(region: str, bucket_name: str) -> None:
    try:
        # Create and upload instance info
        instance_info_filename = create_instance_info(region)
        if instance_info_filename:
            with open(instance_info_filename, "rb") as f:
                upload_s3(bucket_name, instance_info_filename, f.read())
    except Exception as e:
        print(f"Failed to process instance info for region {region}: {e}")
        failed_instance_info.append(region)


def create_today_dataset(bucket_name: str, now: datetime) -> None:
    yesterday_start = datetime.combine(
        (now - timedelta(days=1)).date(), datetime.min.time()
    )
    yesterday_end = datetime.combine(
        (now - timedelta(days=1)).date(), datetime.max.time()
    )
    filename = "prices_today.csv"
    try:
        storage = SyncSpotStorage()
        data = storage._fetch_all_columns(
            QUERY_TODAY_PRICES, (yesterday_start, yesterday_end)
        )
        if not data:
            return None
        with open(filename, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS_PRICES)
            writer.writeheader()
            writer.writerows(data)
        print(f"Data successfully written to {filename}")
        upload_s3(bucket_name, filename, open(filename, "rb").read())
    except Exception as e:
        print(f"Failed to process today's prices: {e}")


def main(start_date: datetime, end_time: datetime) -> None:
    try:
        bucket_name = str(os.getenv("BUCKET_DATASETS"))

        monday_start = get_monday(start_date)
        print(f"Creating datasets from {monday_start} to {end_time} for {REGIONS}")

        with ThreadPoolExecutor(max_workers=3) as executor:
            # Process instance info for each region
            instance_info_futures = [
                executor.submit(process_region_instance_info, region, bucket_name)
                for region in REGIONS
            ]

            # Process prices for each region and week
            price_futures = []
            for week_start in date_range(start=monday_start, end=end_time):
                week_end = week_start + timedelta(days=7)  # Query does <= & >
                for region in REGIONS:
                    price_futures.append(
                        executor.submit(
                            process_region_prices,
                            region,
                            week_start,
                            week_end,
                            bucket_name,
                        )
                    )

            create_today_dataset(bucket_name, end_time)

            # Wait for all tasks to complete
            for future in as_completed(instance_info_futures + price_futures):
                future.result()  # This will raise any exceptions that occurred during execution

    except Exception as e:
        print(f"Failed to create datasets: {e}")
    finally:
        Psycopg2DatabaseManager.close()

        exec_time = datetime.now().strftime("%Y%m%d_%H%M%S")
        if failed_instance_info:
            print(
                f"Failed to process instance info for regions: {failed_instance_info}"
            )
            filename = f"failed_instance_info_{exec_time}.txt"
            with open(filename, "w") as file:
                file.writelines(f"{region}\n" for region in failed_instance_info)
            upload_s3(bucket_name, filename, open(filename, "rb").read())

        if failed_prices:
            print(f"Failed to process prices: {failed_prices}")
            filename = f"failed_prices_{exec_time}.txt"
            with open(filename, "w") as file:
                file.writelines(
                    f"{region}, {start}, {end}\n"
                    for region, start, end in failed_prices
                )
            upload_s3(bucket_name, filename, open(filename, "rb").read())


def lambda_handler(event, context):
    invoke_time_str = event.get("time", None)
    invoke_time = (
        datetime.strptime(invoke_time_str, "%Y-%m-%dT%H:%M:%SZ")
        if invoke_time_str
        else datetime.now()
    )
    start_date = invoke_time - timedelta(
        days=1
    )  # Yesterday, if monday, will get the previous week and complete it
    main(start_date, invoke_time)

    metrics = {
        "num_regions": len(REGIONS),
        "failed_instance_info": len(failed_instance_info),
        "failed_prices": len(failed_prices),
    }
    exec = AWSActionExecutor()
    uploaded = exec.put_metrics_data(
        "Spot/CreateDataset", exec.format_metric_data(metrics, {}, datetime.now())
    )
    if not uploaded:
        raise Exception("An error occurred while uploading metrics")


if __name__ == "__main__":
    # Log configuration details
    print("EXECUTING AS SCRIPT")
    print(f"Start Date: {START_DATE} | End Date: {END_DATE}")
    print(f"Regions: {REGIONS}")
    print(f"PRICES\nQuery: {QUERY_PRICES}\nColumns: {COLUMNS_PRICES}\n")
    print(f"INSTANCE INFO\nQuery: {QUERY_INSTANCE_INFO}\nColumns: {COLUMNS_INSTANCE_INFO}")

    main(START_DATE, END_DATE)
