import datetime
import logging
import os
from packages.data_storage import storage

from packages.empty_logger import empty_logger


def get_logger(process_id: str = "") -> logging.Logger:
    # congigure logging
    logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] [ID: %{process_id}s] %(message)s",
            handlers=[
                logging.FileHandler(f"./logs/{os.path.splitext(os.path.basename(__file__))[0]}.log"),
            ]
        )
    return logging.getLogger()


def complete_data(storage: storage.Storage, timestamp: datetime, logger=empty_logger.EmptyLogger()) -> int:
    try:
        # necesito descartar los duplicados que pertenecen a previous_prices
        last_prices, previous_prices = storage.get_spot_price_curation(timestamp)
        
        last_prices_tuples = set((p[1:5]) for p in last_prices)
        filtered_previous = [price for price in previous_prices if (price[1:5] not in last_prices_tuples)]

        combined_prices = last_prices + filtered_previous
        combined_ids = [price[0] for price in combined_prices]
        
        num = storage.insert_curated_ids(combined_ids, timestamp)
        return num
    
    except Exception as e:
        logger.error(f"An error occurred in complete_data: {e}", exc_info=True)
        return False