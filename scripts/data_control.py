import argparse
from datetime import datetime, timedelta
import logging
import os
import concurrent.futures
from dotenv import load_dotenv
from pandas import date_range
import pytz

from packages.data_collection import aws_data
from packages.data_storage import local, postgres, storage

def get_logger() -> logging.Logger:
    # congigure logging
    logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
            handlers=[
                logging.FileHandler(f"./logs/{os.path.splitext(os.path.basename(__file__))[0]}.log"),
            ]
        )
    return logging.getLogger()

def check_integrity_on_demand(storage, region: str, logger) -> bool:
    """
    Check the integrity of the data in the given storage and region between the given start and end times.

    Args:
        storage (str): The storage to check. Either "database" or "local".
        region (str): The AWS region to check.

    Returns:
        Tuple containing a list of missing tuples and the region checked.
    """
    try:
        aws_client = aws_data.AWSRegionClient(region, logger)
        on_demand_prices = storage.get_on_demand_prices(region)
        
        existing_prices = {tuple(record[0:3]) for record in on_demand_prices}
        all_prices = {(region, instance_type, product_description)
                        for instance_type in aws_client.instance_types
                        for product_description in aws_client.product_description}
        
        missing_prices = all_prices - existing_prices
        
        logger.info(f"{len(missing_prices)} on demand missing for region {region}")
        
        return missing_prices
                
    except Exception as e:
        logger.error(f"An error occurred: {e}", exc_info=True)
        return False


def get_missing_spot_prices_hour(records: 'list[tuple]', availability_zones: 'list[str]', 
                                 instance_types: 'list[str]', product_descriptions: 'list[str]') -> 'tuple[set, dict]':
    """
    Given a list of saved records, a list of instance types, and a list of product descriptions, 
    return a set of missing tuples.

    Args:
    - records (list[tuple]): A list of saved records.
    - instance_types (list[str]): A list of instance types.
    - product_descriptions (list[str]): A list of product descriptions.
        
    Returns:
    - set[tuple]: A set of missing tuples.
    - dict: A dictionary containing the nº of tuples (including missing and existing) and the number of missing tuples.
    """
    if not records:
        return set(), {'region': None, 'on_storage': 0, 'num_combos': 0, 'num_missing_combos': 0, 'num_duplicates': 0}
    
    # Get the retrieval timestamp and region from the first record.
    # id, region, az, it, os, sp, pt, rt
    retreival_timestamp = records[0][7]
    region = records[0][1]
    
    # Create a set of existing tuples from the records
    existing_tuples = {(region, record[2], record[3], record[4], retreival_timestamp) for record in records}
    
    # Create a set of all possible tuples
    all_tuples = {(region, availability_zone[-1], instance_type, product_description, retreival_timestamp) 
                  for instance_type in instance_types 
                  for product_description in product_descriptions 
                  for availability_zone in availability_zones}
    
    # Get the set of missing tuples by subtracting the existing tuples from the set of all tuples
    missing_tuples = all_tuples - existing_tuples
    
    stats = {
        'total': len(all_tuples),
        'missing': len(missing_tuples),
    }
    
    return missing_tuples, stats



def check_integrity_spot(storage, region: str, start_time: datetime, end_time: datetime, logger) -> tuple:
    """
    Check the integrity of the data in the given storage and region between the given start and end times.

    Args:
        storage (str): The storage to check. Either "database" or "local".
        region (str): The AWS region to check.
        start_time (datetime): The start time to check from.
        end_time (datetime): The end time to check until.

    Returns:
        Tuple containing a list of missing tuples and the region checked.
    """
    try:
        aws_client = aws_data.AWSRegionClient(region, logger)
        
        futures = []
        with concurrent.futures.ThreadPoolExecutor() as executor:
            for start in date_range(start=start_time, end=end_time, freq='H'):
                end = start + timedelta(hours=1)
                logger.info(f"Retrieving spot prices for {region} from {start} to {end}")
                futures += [executor.submit(storage.get_spot_prices, region=region, retrieval_timestamp=(start, end))]
            
        all_stats = {'total': 0, 'missing': 0}
        all_missing_tuples = set()
        for future in concurrent.futures.as_completed(futures):
            spot_prices = future.result()
            if not spot_prices: continue
            
            missing_tuples, stats = get_missing_spot_prices_hour(spot_prices,
                aws_client.availability_zones, aws_client.instance_types, aws_client.product_description)
            
            all_missing_tuples.update(missing_tuples)
            all_stats.update(stats)
        
        all_stats['prop_missing'] = all_stats['missing'] / all_stats['total']

        return all_missing_tuples, region, all_stats
                
    except Exception as e:
        logger.error(f"An error occurred: {e}", exc_info=True)
        return False


def main(start_time: datetime or bool, end_time: datetime or bool, on_demand: bool = False, storage: storage.Storage() = None) -> str or bool:
    logger = get_logger()
    logger.info(f"Starting execution at {datetime.now()}")
    
    if not start_time and not end_time:
        start_time = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=2)
        end_time = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
    elif start_time and end_time:
        start_time = start_time.replace(minute=0, second=0, microsecond=0)
        end_time = end_time.replace(minute=0, second=0, microsecond=0)

    # TODO: change timezone if needed
    load_dotenv()
    tz = pytz.timezone(str(os.getenv('TIMEZONE')))
    start_time = tz.localize(start_time)
    end_time = tz.localize(end_time)
    
    if not storage:
        storage = postgres.PostgresClient(logger)
    
    try:
        regions = aws_data.get_regions()
        logger.info(f"Got the following regions: {regions}")
        
        num_missing = 0
        if on_demand:
            logger.info(f"Checking missing on demand prices")
            with concurrent.futures.ThreadPoolExecutor() as executor:
                futures = [executor.submit(check_integrity_on_demand, storage, region, logger) for region in regions]
            
            for future in concurrent.futures.as_completed(futures):
                missing_tuples = future.result()
                num_missing += storage.insert_missing_on_demand_tuples(missing_tuples)

        else:
            logger.info(f"Checking missing spot prices from {start_time} to {end_time}")
            with concurrent.futures.ThreadPoolExecutor() as executor:
                # comprobamos la integridad de los datos por regiones, lanzamos un thread para cada una
                futures = [executor.submit(check_integrity_spot, storage, region, start_time, end_time, logger) for region in regions]
            
            all_stats = dict()
            for future in concurrent.futures.as_completed(futures):
                # obtenemos los datos que faltan y la region que se ha comprobado imprime el resultado
                missing_tuples, region, stats = future.result()
                all_stats[region] = stats
                num_missing += storage.insert_missing_spot_prices(region, missing_tuples)
                storage.insert_missing_spot_prices_log(region, stats, start_time, end_time)

        logger.info(f"Checked {len(regions)} regions. Found {num_missing} missing tuples. Spot: {not on_demand}")
        return f"Checked {len(regions)} regions. Found {num_missing} missing tuples. Spot: {not on_demand}"
    
    except Exception as e:
        logger.error(f"An error occurred: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    logger = get_logger()
    logger.info(f"Starting execution at {datetime.now()}")
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--start", type=str, help="start time in format YYYY-MM-DD-HH. Required if -e (--end) is used.")
    parser.add_argument("-e", "--end", type=str, help="end time in format YYYY-MM-DD-HH")
    parser.add_argument("-l", "--local", type=str, help="check local storage instead of database")
    args = parser.parse_args()
    
    if args.local:
        storage = local.LocalStorage(args.local, logger)
    else:
        storage = postgres.PostgresClient(logger)
    
    if not args.start and args.end:
        logger.error("Start time must be provided if end time is provided")
        exit(1)
    
    start_time, end_time = False, False
    if args.start:
        if not args.end:
            args.end = datetime.now()
  
        start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")
        end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")
    
    if not main(start_time, end_time, storage):  
        # main returned False -> something went wrong
        exit(1)
    
    # everything went well
    exit(0)
    
    