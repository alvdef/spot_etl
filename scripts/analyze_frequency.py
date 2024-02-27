from typing import List, Tuple, Union
import concurrent.futures
import argparse
from datetime import datetime, timezone

from data_collection import AWSInfoRetriever
from database import Psycopg2DatabaseManager, SyncSpotStorage
from scripts.script_utils import handle_dates, group_data

DECILE_PERCENTILES = range(10, 100, 10)


def calculate_price_frequency(
    region: str, grouped_data: List, start_time: datetime, end_time: datetime
) -> List:
    price_freq = list()
    for group, values in grouped_data.items():
        av_zone, instance_type, prod_desc = group
        num_variations = len(values)

        if num_variations > 1:
            timestamps = sorted(values)
            time_diff = [
                (timestamps[i] - timestamps[i - 1]).total_seconds() / 60
                for i in range(1, num_variations)
            ]
            min_time = min(time_diff)
            max_time = max(time_diff)
            mean_time = sum(time_diff) / len(time_diff)
        else:
            min_time = max_time = mean_time = 0

        price_freq.append(
            (
                region,
                av_zone,
                instance_type,
                prod_desc,
                num_variations,
                min_time,
                max_time,
                mean_time,
                start_time,
                end_time,
            )
        )

    return price_freq


def analyze_frequency(
    get_data_out: Tuple, start_time: datetime, end_time: datetime
) -> List[Tuple]:
    region, spot_data, _ = get_data_out
    grouped_data = group_data(spot_data, [2, 3, 4], 6)

    price_frequency = calculate_price_frequency(
        region, grouped_data, start_time, end_time
    )

    return price_frequency


def get_data(
    region: str, retrieval_timestamp: Tuple[datetime, datetime]
) -> Tuple[List, List, str]:
    storage = SyncSpotStorage()
    spot_prices = storage.get_spot_prices(
        regions=[region], retrieval_timestamp=retrieval_timestamp
    )
    return region, spot_prices


def main(
    start_time: Union[datetime, bool], end_time: Union[datetime, bool], task_id: str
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
                        analyze_frequency, thread_future.result(), start_time, end_time
                    )
                )

        for process_future in concurrent.futures.as_completed(process_futures):
            num_stats += storage.insert_price_frequency(process_future.result())

        print(f"Inserted {num_stats} analytics for {len(regions)} regions.")
        return f"Inserted {num_stats} analytics for {len(regions)} regions."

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
