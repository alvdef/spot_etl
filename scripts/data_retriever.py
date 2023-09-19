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
import pytz
import logging
from datetime import datetime, timedelta
from pandas import date_range

from packages.data_collection import aws_data
from packages.data_storage import local, postgres, storage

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


def insert_spot_prices(storage: storage.Storage, region: str, start_time=pytz.UTC) -> 'tuple[int, int]':
    """
    Inserts spot prices into the database for a given region and time period.

    Parameters:
    - logger (logging.Logger): The logger object.
    - storage (postgres.PostgresClient or local.LocalStorage): The storage client object.
    - region (str): The AWS region to retrieve spot prices for.
    - hours (int, optional): The number of hours to retrieve spot prices for. Defaults to 1.

    Returns:
    - int: The number of spot prices inserted into the database.
    """
    ec2_reg = aws_data.AWSRegionClient(region, logger)
    spot_prices, num_new_prices = ec2_reg.spot_prices(start_time)
    
    num_insertions = storage.insert_price_array(region, spot_prices)
    num_az = len(ec2_reg.availability_zones)
    num_it = len(ec2_reg.instance_types)
    
    return region, num_insertions, num_new_prices, num_az, num_it

def insert_spot_prices(region: str, start_time=pytz.UTC) -> 'tuple[int, int]':
    """
    Inserts spot prices into the database for a given region and time period.

    Parameters:
    - region (str): The AWS region to retrieve spot prices for.
    - hours (int, optional): The number of hours to retrieve spot prices for. Defaults to 1.

    Returns:
    - int: The number of spot prices inserted into the database.
    """
    ec2_reg = aws_data.AWSRegionClient(region, logger)
    spot_prices, num_new_prices = ec2_reg.spot_prices(start_time)
    
    num_insertions = storage.insert_price_array(region, spot_prices)
    num_az = len(ec2_reg.availability_zones)
    num_it = len(ec2_reg.instance_types)
    
    return region, num_insertions, num_new_prices, num_az, num_it


def main(storage: storage.Storage, start_time: datetime or bool, end_time: datetime or bool) -> int:
    
    logger.info("Getting available AWS regions...")
    regions = aws_data.get_regions()
    regions = ['us-east-2']
    logger.info(f"Got the following regions: {regions}")
    
    if not start_time and not end_time:
        start_time = datetime.now() - timedelta(hours=1)
        end_time = datetime.now()
    
    logger.info(f"Retrieving spot prices from {start_time} to {end_time}")
    try:
        stats = {}
        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = []
            for hour in date_range(start=start_time, end=end_time, freq='H'):
                futures += [executor.submit(insert_spot_prices, storage, region, hour) for region in regions]
            
            for future in concurrent.futures.as_completed(futures):
                try:
                    region, num_insertions, num_new_prices, num_az, num_it = future.result()
                    if region not in stats:
                        stats[region] = {'num_insertions': 0, 'num_new_prices': 0, 'num_az': num_az, 'num_instance_types': num_it}
                    stats[region]['num_insertions'] += num_insertions
                    stats[region]['num_new_prices'] += num_new_prices
                    stats['total_insertions'] = stats['total_insertions'] + num_insertions if 'total_insertions' in stats else num_insertions
                    stats['total_new_prices'] = stats['total_new_prices'] + num_new_prices if 'total_new_prices' in stats else num_new_prices

                except Exception as e:
                    logger.error(f"An error occurred in insert_spot_prices: {e}", exc_info=True)
                    exit(1)
                    
        for region in regions:
            stats[region]['timestamp'] = pytz.UTC
            stats[region]['region'] = region
            storage.insert_retrieval_log(stats[region])
        
        print(f"Retrieved {stats['total_insertions']} prices ({stats['total_new_prices']} new) from {start_time} to {end_time}")       
        exit(0)
    
    except Exception as e:  
        logger.error(f"An error occurred: {e}", exc_info=True)
        exit(1)


if __name__ == "__main__":
    logger.info(f"Starting execution at {datetime.now()}")
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--start", type=str, help="start time in format YYYY-MM-DD-HH. Required if -e (--end) is used.")
    parser.add_argument("-e", "--end", type=str, help="end time in format YYYY-MM-DD-HH")
    parser.add_argument("-l", "--local", type=str, help="check local storage instead of database")
    args = parser.parse_args()
    
    if not args.local:
        from dotenv import load_dotenv
        load_dotenv()
        host = str(os.getenv('host'))
        user_name = str(os.getenv('USER_NAME'))
        password = str(os.getenv('PASSWORD'))
        db_name = str(os.getenv('DB_NAME'))
        storage = postgres.PostgresClient(host, user_name, password, db_name, logger)
    else:
        storage = local.LocalStorage(args.local, logger)
    
    # parses the dates. if no dates are given, the last hour function is used
    start_time, end_time = None, None
    if args.start:
        # 
        if not args.end:
            args.end = datetime.now()
  
        start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")
        end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")
        main(storage, start_time, end_time)
    
    # prices for the last hour are retrieved
    if not args.start and not args.end:
        main(storage, False, False)
    
    else:
        logger.error("Start time must be provided if end time is provided")
        exit(1)
