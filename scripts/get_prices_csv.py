import argparse
import csv
from datetime import datetime, timezone
import os

from database import Psycopg2DatabaseManager, SyncSpotStorage


def write_to_csv(prices: list[dict], filename: str):
    with open(filename, "a") as csvfile:
        fieldnames = [
            "region",
            "av_zone",
            "instance_type",
            "product_description",
            "price",
            "price_timestamp",
            "retrieval_timestamp",
        ]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        if not os.path.exists(filename):
            writer.writeheader()

        for price in prices:
            writer.writerow(price)


def main(start_time: datetime, end_time: datetime) -> str:
    print(f"Starting at {datetime.now(tz=timezone.utc)}")

    if start_time >= end_time:
        print("Start time is greater than end time")
        return False

    try:
        Psycopg2DatabaseManager.initialize()

        storage = SyncSpotStorage()

        regions = storage.get_regions(spot=True)
        print(f"Regions: {regions}")
        for region in regions:
            prices = storage.get_spot_prices(
                regions=[region], retrieval_timestamp=(start_time, end_time)
            )
            filename = f"{region}_{start_time.strftime('%Y-%m-%d')}_{end_time.strftime('%Y-%m-%d')}.csv"
            write_to_csv(prices, filename)

        return True

    except Exception as e:
        print(f"Error on main: {e}")
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-s",
        "--start",
        type=str,
        help="start time in format YYYY-MM-DD. Required if -e",
    )
    parser.add_argument("-e", "--end", type=str, help="end time in format YYYY-MM-DD")
    args = parser.parse_args()

    if not args.start and args.end:
        exit(1)

    start_time, end_time = False, False
    if args.start:
        if not args.end:
            end_time = datetime.now(tz=timezone.utc)
        else:
            end_time = datetime.strptime(args.end, "%Y-%m-%d")

        start_time = datetime.strptime(args.start, "%Y-%m-%d")

    if not main(start_time, end_time):
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
