import argparse
from datetime import datetime, timezone
import json
from typing import Dict, List, Optional
import boto3


BUCKET_NAME = "eviction-rates"
OUTPUT_FILE = "eviction_analysis_r.csv"


def process_data(data: dict) -> Dict[tuple, float]:
    data_dict = {}
    print(data)
    for region, region_data in data.items():
        for product_description, product_data in region_data.items():
            for instance_type, instance_data in product_data.items():
                pd = "Linux/UNIX" if product_description == "Linux" else "Windows"
                key = (region, instance_type, pd)
                data_dict[key] = instance_data["r"]

    return data_dict


def load_file(file_name: str) -> Optional[Dict]:
    s3 = boto3.Session(profile_name="unizar").client("s3")
    temp_file_name = (
        "/tmp/temp_file.json"  # Temporary file to store the downloaded JSON
    )
    try:
        s3.download_file(BUCKET_NAME, file_name, temp_file_name)
        with open(temp_file_name, "r") as file:
            data = json.load(file)
        return data

    except Exception as e:
        print(f"Error in load_file: {e}")


def list_files() -> List[str]:
    try:
        s3 = boto3.Session(profile_name="unizar").client("s3")
        response = s3.list_objects_v2(Bucket=BUCKET_NAME)
        files = [obj["Key"] for obj in response.get("Contents", [])]
        files.sort()
        return files

    except Exception as e:
        print(f"An error occurred while listing files: {e}")
        return []


def filter_files(
    files: List[str], start_time: datetime, end_time: datetime
) -> List[str]:
    return [
        file
        for file in files
        if start_time
        <= datetime.strptime(file.split(".")[0], "%Y-%m-%d-%H").astimezone(timezone.utc)
        <= end_time
    ]


def main(start_time: datetime, end_time: datetime):
    all_files = list_files()
    last_file = all_files[-1]
    content = load_file(last_file)
    data = process_data(content)


if __name__ == "__main__":
    print(f"Starting execution at {datetime.now(tz=timezone.utc)}")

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
        print("Start time must be provided if end time is provided")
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
    else:
        # If start_time is not provided, use the current time as the default value
        start_time = datetime.now(tz=timezone.utc)
        end_time = datetime.now(tz=timezone.utc)

    if not main(start_time, end_time):
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
