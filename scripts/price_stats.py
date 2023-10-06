import concurrent.futures
import argparse
from dotenv import load_dotenv
import os
import logging
from datetime import datetime
import numpy as np
from collections import defaultdict

from packages.data_collection import aws_data
from packages.data_storage import local, postgres, storage

DECILE_PERCENTILES = range(10, 100, 10)

# congigure logging
logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(f"./logs/{os.path.splitext(os.path.basename(__file__))[0]}.log"),
            logging.StreamHandler()
        ]
    )
logger = logging.getLogger()


# stats: dict de value la tupla y valor de mediana, media, cuartiles, deciles
# (reg, it, os, start, end) -> (mean, median, (q1, q2, q3), deciles) 

def get_stats(storage: storage.Storage, region: str, start_time: datetime, end_time: datetime) -> 'tuple[dict, str]':
    """
    Retrieves data from a specified region and time range, and returns parsed data and region name.

    Args:
    - storage (storage.Storage): An instance of the storage class.
    - region (str): The name of the region to retrieve data from.
    - start_time (datetime): The start time of the time range to retrieve data from.
    - end_time (datetime): The end time of the time range to retrieve data from.

    Returns:
    - tuple[dict, str]: A tuple containing a dictionary of parsed data and the name of the region.
    """
    retrieval_timestamp = (start_time, end_time)
    logger.info(f"Retrieving data from {start_time} to {end_time} in region {region}...")
    parsed_data = storage.get_prices(region=region, retrieval_timestamp=retrieval_timestamp)
    
    return parsed_data, region

# TODO: puedo devolver un dict o una lista 
def analyze_data(parsed_data: list, region: str, start_time: datetime, end_time: datetime) -> 'list[tuple]':
    """
    Analyzes parsed data and returns a list of tuples with statistics about the prices of instances.

    Args:
    - parsed_data (List[Tuple]): A list of tuples with parsed data.
    - region (str): The region to analyze.
    - start_time (datetime): The start time of the analysis.
    - end_time (datetime): The end time of the analysis.

    Returns:
    - List[Tuple]: A list of tuples with the following information:
        - region (str): The region analyzed.
        - instance_type (str): The type of instance.
        - prod_desc (str): The product description.
        - num_prices (int): The number of prices analyzed.
        - on_demand_spot (float): The difference between the on-demand price and the spot price.
        - min (float): The minimum price.
        - max (float): The maximum price.
        - mean (float): The mean price.
        - median (float): The median price.
        - quartiles (Tuple[float, float]): The 25th and 75th percentiles.
        - deciles (Tuple[float, ..., float]): The 10th, 20th, ..., 90th percentiles.
        - start_time (datetime): The start time of the analysis.
        - end_time (datetime): The end time of the analysis.
    """
    if not parsed_data:
        logger.warning(f"No data found ({region})")
        return list()
    
    grouped_data = defaultdict(list)
    for entry in parsed_data:
        instance_type = entry[2]
        prod_desc = entry[3]
        value = entry[4]
        grouped_data[(instance_type, prod_desc)].append(value)
    
    # TODO: que hacer cuando no hay precios para esa instancia?
    aws_client = aws_data.AWSRegionClient(region, logger)
    price_stats = list()
    for group, values in grouped_data.items():
        instance_type, prod_desc = group 
        num_prices = len(values)
        min = np.min(values)
        max = np.max(values)
        mean = np.mean(values)
        median = np.median(values)
        quartiles = np.percentile(values, [25, 75])
        deciles = np.percentile(values, DECILE_PERCENTILES)
        on_demand_price = aws_client.on_demand_price(region, instance_type, prod_desc)
        on_demand_spot = (on_demand_price / mean) - 1  # .9/.8 - 1 = 12.5% (rebaja de precio al usar spot)
        
        price_stats.append((region, instance_type, prod_desc, num_prices, on_demand_spot, min, max, mean, median, *quartiles, *deciles, start_time, end_time))            

    return price_stats


def main(storage: storage.Storage, start_time: datetime, end_time: datetime) -> bool:
    """
    This function calculates and stores the price statistics for the specified time range and storage type.

    Args:
    - storage (storage.Storage): The storage to check. Either "database" or "local".
    - start_time (datetime): The start time to check from.
    - end_time (datetime): The end time to check until.

    Returns:
    - bool: True if the calculations are completed successfully. False otherwise.
    """
    try:
        regions = aws_data.get_regions()
        # regions = ['ap-south-1']
        
        with concurrent.futures.ThreadPoolExecutor() as thread_executor, concurrent.futures.ProcessPoolExecutor() as process_executor:
            thread_futures = [thread_executor.submit(get_stats, storage, region, start_time, end_time) for region in regions]
            process_futures = []
            for thread_future in concurrent.futures.as_completed(thread_futures):
                process_futures.append(process_executor.submit(analyze_data, *thread_future.result(), start_time, end_time))

            for process_future in concurrent.futures.as_completed(process_futures):
                try:
                    price_stats = process_future.result()
                    storage.insert_price_stats(price_stats)
                except Exception as e:
                    logger.error(f"An error occurred in analyze_data: {e}", exc_info=True)
        
        return True

    except Exception as e:
        logger.error(f"An error occurred in main: {e}", exc_info=True)
        return False
    

if __name__ == "__main__":
    logger.info(f"Starting execution at {datetime.now()}")
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--start", type=str, help="start time in format YYYY-MM-DD-HH")
    parser.add_argument("-e", "--end", type=str, help="end time in format YYYY-MM-DD-HH")    
    parser.add_argument("-l", "--local", type=str, help="check local storage instead of database")
    args = parser.parse_args()

    if args.start is None or args.end is None:
        logger.error("Start and end times must be provided")
        exit(1)
    
    start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")
    end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")

    storage = None
    if not args.local:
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
    
    if main(storage, start_time, end_time):
        exit(0)
    else:
        exit(1)