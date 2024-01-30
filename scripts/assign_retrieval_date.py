from typing import Optional, Union
import argparse
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
import pytz

from packages.database.interfaces import AbstractSpotStorage
from packages.database.sync.database_manager import Psycopg2DatabaseManager
from packages.database.sync.spot_storage import SyncSpot
from utils import get_logger, complete_data


def main(
    task_id: str,
    start_time: Union[datetime, bool],
    end_time: Union[datetime, bool],
    storage: Optional[AbstractSpotStorage] = None,
) -> str or bool:
    """
    Retrieve spot prices for a given time range and store them in a database.

    Parameters:
    - start_time (datetime or bool): Start time of the time range to retrieve spot prices from. If False, defaults to one hour ago.
    - end_time (datetime or bool): End time of the time range to retrieve spot prices from. If False, defaults to now.
    - storage (Storage): Storage object to store the retrieved spot prices. If None, defaults to a SyncSpot object.

    Returns:
    - str or bool: A string with the number of retrieved spot prices and the time range, or False if an error occurred.
    """
    logger = get_logger(__name__, task_id)
    logger.info(f"Starting execution at {datetime.now()} for {task_id}")

    if isinstance(start_time, bool):
        start_time = datetime.now().replace(
            minute=0, second=0, microsecond=0
        ) - timedelta(hours=2)

    if isinstance(end_time, bool):
        end_time = datetime.now().replace(
            minute=0, second=0, microsecond=0
        ) - timedelta(hours=1)

    if start_time and isinstance(start_time, datetime):
        start_time = start_time.replace(minute=0, second=0, microsecond=0)

    if end_time and isinstance(end_time, datetime):
        end_time = end_time.replace(minute=0, second=0, microsecond=0)

    try:
        Psycopg2DatabaseManager.initialize()
        if not storage:
            storage = SyncSpot(logger=logger)

        load_dotenv()
        tz = pytz.timezone(str(os.getenv("TIMEZONE")))
        start_time = tz.localize(start_time)
        end_time = tz.localize(end_time)

        total_prices = complete_data(storage, start_time, end_time, logger)

        msg = f"From {start_time} to {end_time}. Total prices (including previous) = {total_prices}."

        logger.info(msg)
        return msg

    except Exception as e:
        logger.error(f"Error on main: {e}", exc_info=True)
        return "Error on main"


if __name__ == "__main__":
    logger = get_logger(__name__)
    logger.info(f"Starting execution at {datetime.now()}")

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
    parser.add_argument(
        "-l", "--local", type=str, help="check local storage instead of database"
    )
    parser.add_argument(
        "-od",
        "--ondemand",
        type=bool,
        default=False,
        help="retreives on demand prices instead",
    )
    args = parser.parse_args()

    if not args.start and args.end:
        logger.error("Start time must be provided if end time is provided")
        exit(1)

    start_time, end_time = False, False
    if args.start:
        if not args.end:
            end_time = datetime.now()
        else:
            end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")

        start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")

    if not main("", start_time, end_time, args.ondemand):
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
