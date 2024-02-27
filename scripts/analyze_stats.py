from typing import List, Tuple, Union
import concurrent.futures
import argparse
from datetime import datetime, timezone
import numpy as np

from data_collection import AWSInfoRetriever
from database import Psycopg2DatabaseManager, SyncSpotStorage
from scripts.script_utils import handle_dates, group_data

DECILE_PERCENTILES = range(10, 100, 10)


def calculate_price_stats(
    region: str,
    grouped_spot_data: List,
    grouped_ondemand_data: List,
    start_time: datetime,
    end_time: datetime,
) -> List:
    price_stats = []
    for group, values in grouped_spot_data.items():
        instance_type, prod_desc = group
        num_prices = len(values)
        min_price = np.min(values)
        max_price = np.max(values)
        mean_price = np.mean(values)
        median_price = np.median(values)
        quartiles = np.percentile(values, [25, 75])
        deciles = np.percentile(values, DECILE_PERCENTILES)

        ondemand = grouped_ondemand_data.get((instance_type, prod_desc), 0.0)
        spot_discount = float((ondemand - mean_price) / ondemand) if ondemand else None
        price_stats.append(
            (
                region,
                instance_type,
                prod_desc,
                num_prices,
                spot_discount,
                min_price,
                max_price,
                mean_price,
                median_price,
                *quartiles,
                *deciles,
                start_time,
                end_time,
            )
        )

    return price_stats


def analyze_stats(
    get_data_output: Tuple, start_time: datetime, end_time: datetime
) -> List:
    region, spot_data, ondemand_data = get_data_output

    # indice 3: instance_type, indice 4: prod_desc, indice 5: spot_price
    grouped_spot_data = group_data(spot_data, [3, 4], 5)
    # indice 1 instace_type, indice 2: prod_desc, indice 3: ondemand_price
    grouped_ondemand_data = group_data(ondemand_data, [1, 2], 3)

    price_stats = calculate_price_stats(
        region, grouped_spot_data, grouped_ondemand_data, start_time, end_time
    )

    return price_stats


def get_data(
    region: str, retrieval_timestamp: Tuple[datetime, datetime]
) -> Tuple[List, List, str]:
    storage = SyncSpotStorage()
    spot_prices = storage.get_spot_prices(
        regions=[region], retrieval_timestamp=retrieval_timestamp
    )
    on_demand_prices = storage.get_on_demand_prices(region=region)

    return region, spot_prices, on_demand_prices


def main(
    start_time: Union[datetime, bool],
    end_time: Union[datetime, bool],
    task_id: str = "",
) -> bool:
    print(f"Starting at {datetime.now(tz=timezone.utc)} for {task_id}")
    start_time, end_time = handle_dates(start_time, end_time)

    print(f"Generating stats for prices from {start_time} to {end_time}")
    try:
        Psycopg2DatabaseManager.initialize()
        storage = SyncSpotStorage()
        aws_data = AWSInfoRetriever()

        regions = aws_data.regions
        print(f"Got the following regions: {regions}")

        num_stats = 0
        with concurrent.futures.ThreadPoolExecutor() as thread_executor, concurrent.futures.ProcessPoolExecutor() as process_executor:
            thread_futures = [
                thread_executor.submit(get_data, region, (start_time, end_time))
                for region in regions
            ]
            process_futures = []
            for thread_future in concurrent.futures.as_completed(thread_futures):
                print(f"Got data for {thread_future.result()[0]}. Starting analysis.")
                process_futures.append(
                    process_executor.submit(
                        analyze_stats, thread_future.result(), start_time, end_time
                    )
                )

        for process_future in concurrent.futures.as_completed(process_futures):
            num_stats += storage.insert_price_stats(process_future.result())

        print(f"Inserted {num_stats} analytics - {len(regions)} regions.")
        return True

    except Exception as e:
        print(f"An error occurred in main: {e}")
        return False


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
