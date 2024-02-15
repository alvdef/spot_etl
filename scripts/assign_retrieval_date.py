from typing import Optional, Union
from collections import defaultdict
import pytz
import argparse
import os
import logging
from datetime import datetime, timedelta
from dotenv import load_dotenv
from pandas import date_range


from database import AbstractSpotStorage, Psycopg2DatabaseManager, SyncSpotStorage
from log import get_logger_nm, EmptyLogger


def complete_data(
    storage: AbstractSpotStorage,
    start_time: datetime,
    end_time: datetime,
    logger: logging.Logger = EmptyLogger(),
):
    try:
        timestamps = [
            timestamp.astimezone(pytz.utc)
            for timestamp in date_range(start=start_time, end=end_time, freq="h")
        ]
        logger.info(
            f"Complete. {timestamps[0]} -- {timestamps[-1]}. Total: {len(timestamps)}"
        )

        # 1. Obtenemos precios de la hora anterior
        # 2. Los ordenamos por fecha
        # 3. Obtenemos las combinaciones de precios. Una por combinacion (la de mayor fecha al estar ordenada la lista)
        prev_all = storage.get_spot_prices(
            retrieval_timestamp=(start_time - timedelta(hours=1), start_time)
        )
        prev_all.sort(key=lambda x: x[6])

        prev_id_comb = {tuple(price[1:5]): price[0] for price in prev_all}
        logger.info(
            f"Completer: Previous prices (total: {len(prev_all)} - combos: {len(prev_id_comb)})"
        )

        for timestamp in timestamps:
            # 1. Obtenemos precios de la hora actual. Si no hay precios, no hay nada que hacer y salimos
            # 2. Los ordenamos por fecha. El append se hace en orden de fecha
            last_all = storage.get_spot_price_curation(timestamp)
            if not last_all:
                logger.info(f"Completer: S {timestamp} - No new prices. Returning")
                return True
            
            last_all.sort(key=lambda x: x[5])
            logger.info(
                f"Completer: S {timestamp} {len(last_all)} new prices - {len(prev_id_comb)} prev combos"
            )

            # Diccionario de listas de ids por combinacion de precios (ordenados por fecha). Nuevo para cada
            # timestamp
            last_id_comb = defaultdict(list)
            for price in last_all:
                last_id_comb[tuple(price[1:5])].append(price[0])

            num_combos_ret = len(last_id_comb.keys())

            # Añadimos el id de las combinaciones de precios (claves) que no esten en last_id_comb. Solo un id.
            last_id_comb.update(
                {
                    comb: [id]
                    for comb, id in prev_id_comb.items()
                    if comb not in last_id_comb
                }
            )

            num_combos_tot = len(last_id_comb.keys())
            num_tot_prices = sum([len(id) for id in last_id_comb.values()])

            combined_ids = [id for sublist in last_id_comb.values() for id in sublist]
            num_insert = storage.insert_curated_ids(combined_ids, timestamp)

            logger.info(
                f"Completer: F {timestamp} - {num_combos_ret} combos retrieved - {num_combos_tot} combos total - {num_tot_prices} prices total - {num_insert} inserted\n"
            )

            # Filtramos last_id_comb para quedarnos con la combinacion de mayor fecha (la ultima en la lista)
            prev_id_comb = {comb: id[-1] for comb, id in last_id_comb.items()}

        return True

    except Exception as e:
        logger.error(f"An error occurred in complete_data: {e}", exc_info=True)
        return False


def main(
    task_id: str,
    start_time: Union[datetime, bool],
    end_time: Union[datetime, bool],
    storage: Optional[AbstractSpotStorage] = None,
) -> str:
    """
    Retrieve spot prices for a given time range and store them in a database.

    Parameters:
    - start_time (datetime or bool): Start time of the time range to retrieve spot prices from. If False, defaults to one hour ago.
    - end_time (datetime or bool): End time of the time range to retrieve spot prices from. If False, defaults to now.
    - storage (Storage): Storage object to store the retrieved spot prices. If None, defaults to a SyncSpotStorage object.

    Returns:
    - str: A string with the number of retrieved spot prices and the time range, or False if an error occurred.
    """
    logger = get_logger_nm(__name__, task_id)
    logger.info(f"Starting execution at {datetime.now(tz=timezone.utc)} for {task_id}")

    if isinstance(start_time, bool):
        start_time = datetime.now(tz=timezone.utc).replace(
            minute=0, second=0, microsecond=0
        ) - timedelta(hours=2)

    if isinstance(end_time, bool):
        end_time = datetime.now(tz=timezone.utc).replace(
            minute=0, second=0, microsecond=0
        ) - timedelta(hours=1)

    if start_time and isinstance(start_time, datetime):
        start_time = start_time.replace(minute=0, second=0, microsecond=0)

    if end_time and isinstance(end_time, datetime):
        end_time = end_time.replace(minute=0, second=0, microsecond=0)

    try:
        Psycopg2DatabaseManager.initialize()
        if not storage:
            storage = SyncSpotStorage(logger=logger)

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
        exit(1)

    start_time, end_time = False, False
    if args.start:
        if not args.end:
            end_time = datetime.now(tz=timezone.utc)
        else:
            end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")

        start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")

    if not main("", start_time, end_time, args.ondemand):
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
