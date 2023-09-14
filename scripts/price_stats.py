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
    retrieval_timestamp = (start_time, end_time)
    parsed_data = storage.get_prices(region=region, retrieval_timestamp=retrieval_timestamp)
    
    return parsed_data, region

# TODO: puedo devolver un dict o una lista 
def analyze_data(parsed_data: list, region: str, start_time: datetime, end_time: datetime) -> 'list[tuple]':
    grouped_data = defaultdict(list)
    for entry in parsed_data:
        instance_type = entry[2]
        prod_desc = entry[3]
        value = entry[4]
        grouped_data[(instance_type, prod_desc)].append(value)
    
    aws_client = aws_data.AWSRegionClient(region)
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
        on_demand_price = aws_client.get_on_demand_price(region, instance_type, prod_desc)
        on_demand_spot = (on_demand_price / mean) - 1  # .9/.8 - 1 = 12.5% (rebaja de precio al usar spot)
        
        price_stats.append((region, instance_type, prod_desc, num_prices, on_demand_spot, min, max, mean, median, *quartiles, *deciles, start_time, end_time))            

    return price_stats


def main(storage: storage.Storage, start_time: datetime, end_time: datetime) -> bool:
    """
    (complete)

    Args:
        - storage (str): The storage to check. Either "database" or "local".
        - start_time (datetime): The start time to check from.
        - end_time (datetime): The end time to check until.

    Returns:
        True if the calculations are completed successfully.
    """
    try:
        regions = aws_data.get_regions()
        regions = ['ap-south-1']
        
        results = []
        with concurrent.futures.ThreadPoolExecutor() as thread_executor, concurrent.futures.ProcessPoolExecutor() as process_executor:
            thread_futures = [thread_executor.submit(get_stats, storage, region, start_time, end_time) for region in regions]
            process_futures = [process_executor.submit(analyze_data, parsed_data, region) for parsed_data, region in thread_futures]
            for future in concurrent.futures.as_completed(process_futures):
                try:
                    price_stats = future.result()
                    print(price_stats)
                    results.append(price_stats)
                except Exception as e:
                    logger.error(f"An error occurred in analyze_data: {e}", exc_info=True)
        
        return results
    
    except Exception as e:
        logger.error(f"An error occurred in main: {e}", exc_info=True)
        return False



if __name__ == "__main__":
    logger.info(f"Starting execution at {datetime.now()}")
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--start", type=str, help="start time in format YYYY-MM-DD HH:MM:SS")
    parser.add_argument("-e", "--end", type=str, help="end time in format YYYY-MM-DD HH:MM:SS")    
    parser.add_argument("-l", "--local", type=str, help="check local storage instead of database")
    args = parser.parse_args()
    logger.info(args)

    if args.start is None or args.end is None:
        logger.error("Start and end times must be provided")
        exit(1)
    
    start_time = datetime.strptime(args.start, "%Y-%m-%d %H:%M:%S")
    end_time = datetime.strptime(args.end, "%Y-%m-%d %H:%M:%S")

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
    
    main(storage, start_time, end_time)
    
    exit(0)
    
