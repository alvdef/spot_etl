from datetime import datetime, timedelta
import logging
import os
from typing import Any, Dict

from pandas import date_range
import pytz
from packages.database.interfaces import AbstractSpotStorage

from packages.empty_logger.empty_logger import EmptyLogger


class ContextLoggerAdapter(logging.LoggerAdapter):
    extra: Dict[str, Any] = {}  # Add this line to declare the type of extra

    def process(self, msg, kwargs):
        process_id = self.extra.get("process_id")
        if process_id:
            return "[ID: %s] %s" % (process_id, msg), kwargs
        else:
            return msg, kwargs


def get_logger(invoker_name: str, process_id: str = "") -> logging.Logger:
    logger_name = get_file_basename(invoker_name)
    # Create a custom logger
    logger = logging.getLogger(logger_name)

    # Set the level of this logger
    logger.setLevel(logging.INFO)

    # Check if logger already has handlers to avoid duplicate logs
    if not logger.handlers:
        # Create handlers
        handler = logging.FileHandler(f"./logs/{logger_name}.log")
        handler.setLevel(logging.INFO)

        # Create formatters and add it to handlers
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        handler.setFormatter(formatter)

        # Add handlers to the logger
        logger.addHandler(handler)

    return ContextLoggerAdapter(logger, {"process_id": process_id})  # type: ignore


def get_file_basename(file_path: str) -> str:
    name = os.path.split(file_path)[1]
    # Eliminar el primer carácter (el punto) de la extensión
    ext = os.path.splitext(name)[1][1:]
    return ext


# def _complete_data(storage: storage.Storage, timestamp: datetime, logger=empty_logger.EmptyLogger()) -> int:
#     try:
#         # necesito descartar los duplicados que pertenecen a previous_prices
#         last_prices, previous_prices = storage.get_spot_price_curation(timestamp)

#         last_prices_tuples = set((p[1:5]) for p in last_prices)
#         filtered_previous = [price for price in previous_prices if (price[1:5] not in last_prices_tuples)]

#         combined_prices = last_prices + filtered_previous
#         combined_ids = [price[0] for price in combined_prices]

#         num = storage.insert_curated_ids(combined_ids, timestamp)
#         return num

#     except Exception as e:
#         logger.error(f"An error occurred in complete_data: {e}", exc_info=True)
#         return False


def complete_data(
    storage: AbstractSpotStorage,
    start_time: datetime,
    end_time: datetime,
    logger: logging.Logger = EmptyLogger(),
) -> int:
    try:
        # Retrieve last_prices only once
        # _, previous_prices = storage.get_spot_price_curation(start_time)
        previous_prices = storage.get_spot_prices(
            retrieval_timestamp=(start_time, start_time + timedelta(hours=1))
        )

        # Create a dictionary with the tuple of prices as the key and the id as the value
        price_dict = {(p[1:5]): p[0] for p in previous_prices}

        total_prices = 0

        for timestamp in date_range(start=start_time, end=end_time, freq="H"):
            timestamp = timestamp.astimezone(pytz.utc)
            logger.info(f"Completing data for {timestamp}")

            # Retrieve previous_prices for each timestamp
            last_prices = storage.get_spot_price_curation(timestamp)

            # Add prices from previous_prices to the dictionary, but only if they're not already in the dictionary
            for price in last_prices:
                price_dict[price[1:5]] = price[0]

            # The values of the dictionary are the combined ids
            combined_ids = list(price_dict.values())

            num = storage.insert_curated_ids(combined_ids, timestamp)
            total_prices += num

        return total_prices

    except Exception as e:
        logger.error(f"An error occurred in complete_data: {e}", exc_info=True)
        return False
