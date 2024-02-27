from typing import Union
import argparse
from datetime import datetime, timezone
import pandas as pd

from database import Psycopg2DatabaseManager, SyncSpotStorage
from scripts.script_utils import handle_dates


def main(
    start_time: Union[datetime, bool], end_time: Union[datetime, bool]
) -> Union[str, bool]:

    print(f"Starting execution at {datetime.now(tz=timezone.utc)}")
    start_time, end_time = handle_dates(start_time, end_time)

    try:
        Psycopg2DatabaseManager().initialize()
        storage = SyncSpotStorage()

        prices = storage.get_spot_prices(retrieval_timestamp=(start_time, end_time))
        prices_df = pd.DataFrame(prices)

        print(prices_df.head())

        # TODO: Add your analysis here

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
            end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")
        start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")

    if not main(start_time, end_time):
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
