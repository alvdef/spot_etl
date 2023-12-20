import datetime
import logging
import os
from packages.data_storage import storage

from packages.empty_logger import empty_logger

class ContextLoggerAdapter(logging.LoggerAdapter):
    def process(self, msg, kwargs):
        return '[ID: %s] %s' % (self.extra['process_id'], msg), kwargs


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
        formatter = logging.Formatter(
            '%(asctime)s [%(levelname)s] %(message)s')
        handler.setFormatter(formatter)

        # Add handlers to the logger
        logger.addHandler(handler)

    return ContextLoggerAdapter(logger, {'process_id': process_id})


def get_file_basename(file_path: str) -> str:
    name = os.path.split(file_path)[1]
    # Eliminar el primer carácter (el punto) de la extensión
    ext = os.path.splitext(name)[1][1:]
    return ext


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