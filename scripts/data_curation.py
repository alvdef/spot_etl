import argparse
from datetime import datetime, timedelta
import logging
import os
import concurrent.futures
from pandas import date_range

from packages.data_collection import aws_data
from packages.data_storage import local, postgres, storage

logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(f"./logs/{os.path.splitext(os.path.basename(__file__))[0]}.log"),
            logging.StreamHandler()
        ]
    )
logger = logging.getLogger()


def complete_data(storage: storage.Storage, region: str, start_time: datetime, end_time: datetime) -> None:
    
    try:
        missing_prices = storage.get_missing_prices(region, start_time, end_time)
        num_prices = storage.insert_missing_prices(region, missing_prices)
        return len(missing_prices) == num_prices
    
    except Exception as e:
        logger.error(f"An error occurred in complete_data: {e}", exc_info=True)
        return False

def main(storage: storage.Storage, start_time: datetime, end_time: datetime) -> bool:
    
    regions = aws_data.get_regions()
    regions = ['eu-west-1']
    logger.info(f"Got the following regions: {regions}")
    
    
    with concurrent.futures.ThreadPoolExecutor() as executor:
        # comprobamos la integridad de los datos por regiones, lanzamos un thread para cada una
        futures = [executor.submit(complete_data, storage, region, start_time, end_time) for region in regions]
        
        for future in concurrent.futures.as_completed(futures):
            try:
                # obtenemos los datos que faltan y la region que se ha comprobado imprime el resultado
                future.result()

            except Exception as e:
                logger.error(f"An error occurred in main: {e}", exc_info=True)
                return False
    return True


if __name__ == "__main__":
    """
    Entry point for the script. Parses command line arguments and starts the integrity check.
    """
    logger.info(f"Starting execution at {datetime.now()}")
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--start", type=str, help="start time in format YYYY-MM-DD-HH")
    parser.add_argument("-e", "--end", type=str, help="end time in format YYYY-MM-DD-HH")
    parser.add_argument("-l", "--local", type=str, help="check local storage instead of database")
    args = parser.parse_args()

    storage = None
    if not args.local:
        from dotenv import load_dotenv
        logger.info("Using database storage...")
        load_dotenv()
        host = str(os.getenv('host'))
        user_name = str(os.getenv('USER_NAME'))
        password = str(os.getenv('PASSWORD'))
        db_name = str(os.getenv('DB_NAME'))
        storage = postgres.PostgresClient(host, user_name, password, db_name, logger)
    else:
        logger.info("Using local storage...")
        storage = local.LocalStorage(args.local, logger)
        
    start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")
    end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")
    
    if main(storage, start_time, end_time):
        exit(0)
    else:
        exit(1)