from collections import defaultdict
from datetime import datetime, timedelta
from functools import total_ordering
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


def complete_data(
    storage: AbstractSpotStorage,
    start_time: datetime,
    end_time: datetime,
    logger: logging.Logger = EmptyLogger(),
):
    try:
        timestamps = [
            timestamp.astimezone(pytz.utc)
            for timestamp in date_range(start=start_time, end=end_time, freq="H")
        ]
        logger.info(f"Timestamps from {timestamps[0]} to {timestamps[-1]}. Total: {len(timestamps)}")

        # 1. Obtenemos precios de la hora anterior
        # 2. Los ordenamos por fecha
        # 3. Obtenemos las combinaciones de precios. Una por combinacion (la de mayor fecha al estar ordenada la lista)
        prev_all = storage.get_spot_prices(
            retrieval_timestamp=(start_time - timedelta(hours=1), start_time)
        )
        prev_all.sort(key=lambda x: x[6])
        
        prev_id_comb = {tuple(price[1:5]): price[0] for price in prev_all}
        logger.info(f"Completer: Previous prices (total: {len(prev_all)} - combos: {len(prev_id_comb)})")

        for timestamp in timestamps:
            # 1. Obtenemos precios de la hora actual
            # 2. Los ordenamos por fecha. El append se hace en orden de fecha
            last_all = storage.get_spot_price_curation(timestamp)
            last_all.sort(key=lambda x: x[5])
            logger.info(f"Completer: S {timestamp} {len(last_all)} new prices - {len(prev_id_comb)} prev combos")

            # Diccionario de listas de ids por combinacion de precios (ordenados por fecha). Nuevo para cada
            # timestamp
            last_id_comb = defaultdict(list)
            for price in last_all:
                last_id_comb[tuple(price[1:5])].append(price[0])
            
            num_combos_ret = len(last_id_comb.keys())

            # Añadimos el id de las combinaciones de precios (claves) que no esten en last_id_comb. Solo un id.
            last_id_comb.update({comb: [id] for comb, id in prev_id_comb.items() if comb not in last_id_comb})
            
            num_combos_tot = len(last_id_comb.keys())
            num_tot_prices = sum([len(id) for id in last_id_comb.values()])       

            combined_ids = [id for sublist in last_id_comb.values() for id in sublist]
            num_insert = storage.insert_curated_ids(combined_ids, timestamp)

            logger.info(f"Completer: F {timestamp} - {num_combos_ret} combos retrieved - {num_combos_tot} combos total - {num_tot_prices} prices total - {num_insert} inserted\n")
            
            # Filtramos last_id_comb para quedarnos con la combinacion de mayor fecha (la ultima en la lista)
            prev_id_comb = {comb: id[-1] for comb, id in last_id_comb.items()}

        return True

    except Exception as e:
        logger.error(f"An error occurred in complete_data: {e}", exc_info=True)
        return False
