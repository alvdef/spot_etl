"""
This module provides functionality for retrieving and storing AWS spot prices.

Usage:
    To execute, it is recommended to run in the background:
    - nohup /bin/python3 main.py &
    - program crontab (crontab -e): 0 * * * * /bin/python3 /path/to/file/main.py

Attributes:
    logger (logging.Logger): The logger object.
    storage (postgres.PostgresClient or local.LocalStorage): The storage client object.
    region (str): The AWS region to retrieve spot prices for.
    hours (int, optional): The number of hours to retrieve spot prices for. Defaults to 1.
    days (int): The number of days to retrieve spot prices for.
"""

import concurrent.futures
import argparse
import os
import logging
from datetime import datetime, timedelta
from pandas import date_range
import pytz

from packages.data_collection import aws_data
from packages.data_storage import local, postgres, storage

def get_logger(log_dir) -> logging.Logger:
    # congigure logging
    logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
            handlers=[
                logging.FileHandler(f"./logs/{os.path.splitext(os.path.basename(__file__))[0]}.log"),
            ]
        )
    return logging.getLogger()



def region_retrieval(region: str, start_time: datetime, end_time: datetime, logger=None) -> 'tuple[str, list, dict]':
    """
    Retrieves spot prices for a given region and time period.
    Retrieves spot prices for a given region and time period.

    Parameters:
    - region (str): The AWS region to retrieve spot prices for.
    - start_time (datetime): The start time for retrieving spot prices.
    - end_time (datetime): The end time for retrieving spot prices.
    - start_time (datetime): The start time for retrieving spot prices.
    - end_time (datetime): The end time for retrieving spot prices.

    Returns:
    A tuple containing:
    - str: The AWS region.
    - list: The list of spot prices.
    - dict: Statistics including the total number of spot prices, new spot prices, availability zones, and instance types.
    A tuple containing:
    - str: The AWS region.
    - list: The list of spot prices.
    - dict: Statistics including the total number of spot prices, new spot prices, availability zones, and instance types.
    """
    try:
        ec2_reg = aws_data.AWSRegionClient(region, logger)
        spot_prices = []
        
        for hour in date_range(start=start_time, end=end_time, freq='H'):
            spot_prices_hour = ec2_reg.spot_prices_hour(hour)
            spot_prices.extend(spot_prices_hour)
        
        stats = {
            'region': region,
            'num_prices': len(spot_prices),
            'num_az': len(ec2_reg.availability_zones),
            'num_it': len(ec2_reg.instance_types)
        }
        
        return region, spot_prices, stats
    
    except Exception as e:
        logger.error(f"Error in region_retrieval ({region}): {e}", exc_info=True)
        return region, [], {'region': region, 'num_prices': 0, 'num_az': 0, 'num_it': 0}


def main(start_time: datetime or bool, end_time: datetime or bool, log_dir: str) -> bool:
    """
    Retrieves spot prices from AWS for a given time range and stores them in a database.
    
    Args:
    - storage (storage.Storage): An instance of the Storage class used to store the retrieved data.
    - start_time (datetime or bool): The start time of the time range to retrieve spot prices for. If False, defaults to 1 hour ago.
    - end_time (datetime or bool): The end time of the time range to retrieve spot prices for. If False, defaults to now.
    
    Retrieves spot prices from AWS for a given time range and stores them in a database.
    
    Args:
    - storage (storage.Storage): An instance of the Storage class used to store the retrieved data.
    - start_time (datetime or bool): The start time of the time range to retrieve spot prices for. If False, defaults to 1 hour ago.
    - end_time (datetime or bool): The end time of the time range to retrieve spot prices for. If False, defaults to now.
    
    Returns:
    - bool: True if the retrieval was successful, False otherwise.
    """
    logger = get_logger(log_dir)
    logger.info(f"Starting execution at {datetime.now()}")
    
    regions = aws_data.get_regions()
    regions = ['us-east-1']
    
    logger.info(f"Got the following regions: {regions}")
    
   
    if not start_time and not end_time:
        start_time = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
        end_time = datetime.now().replace(minute=0, second=0, microsecond=0)

    # TODO: change timezone if needed
    tz = pytz.timezone('Europe/Madrid')
    start_time = tz.localize(start_time)
    end_time = tz.localize(end_time)
    logger.info(f"Retrieving spot prices from {start_time} to {end_time}")
    
    
    try:
        new_prices = 0
        with concurrent.futures.ThreadPoolExecutor() as exec:
            futures = [exec.submit(region_retrieval, region, start_time, end_time, logger) for region in regions]
        
        storage = postgres.PostgresClient() 
        for future in concurrent.futures.as_completed(futures):
            region, spot_prices, reg_stats = future.result()
            new_prices += reg_stats['num_prices']
            storage.insert_price_array(region, spot_prices)   
            storage.insert_retrieval_log(reg_stats, start_time, end_time)      
                        
        logger.info(f"Retrieved {new_prices} prices from {start_time} to {end_time}")   
        return f"Retrieved {new_prices} prices from {start_time} to {end_time} for {len(regions)} regions"    
        
    except Exception as e:  
        logger.error(f"Error on main: {e}", exc_info=True)
        return False
        logger.error(f"Error on main: {e}", exc_info=True)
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
    
    if not main(storage, start_time, end_time):  
        # main returned False -> something went wrong
        exit(1)
    
    # everything went well
    exit(0)
    
    if not main(storage, start_time, end_time):  
        # main returned False -> something went wrong
        exit(1)
    
    # everything went well
    exit(0)