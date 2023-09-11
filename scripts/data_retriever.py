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
from dotenv import load_dotenv
import os
import pytz
import logging
from datetime import datetime
import pandas as pd

from packages.data_collection import aws_data
from packages.data_storage import local, postgres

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


def insert_spot_prices(storage, region: str, start_time=pytz.UTC) -> int:
    """
    Inserts spot prices into the database for a given region and time period.

    Parameters:
        logger (logging.Logger): The logger object.
        storage (postgres.PostgresClient or local.LocalStorage): The storage client object.
        region (str): The AWS region to retrieve spot prices for.
        hours (int, optional): The number of hours to retrieve spot prices for. Defaults to 1.

    Returns:
        int: The number of spot prices inserted into the database.
    """
    ec2_reg = aws_data.AWSRegionClient(region, logger)
    spot_prices = ec2_reg.spot_prices(start_time)
    
    return storage.insert_price_array(region, spot_prices)
    
    
def last_hour(database: postgres.PostgresClient, regions: list) -> int:
    """
    Retrieves and inserts the latest spot prices into the database.

    Parameters:
        database (postgres.PostgresClient): The database client object.
        regions (list): The list of AWS regions to retrieve spot prices for.

    Returns:
        int: The number of spot prices inserted into the database.
    """
    num_prices = 0
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = [executor.submit(insert_spot_prices, database, region) for region in regions]
        
        for future in concurrent.futures.as_completed(futures):
            try:
                item_count = future.result()
                num_prices += item_count
                logger.info(f"{item_count} spot prices inserted into the database.")
            except Exception as e:
                logger.error(f"An error occurred: {e}", exc_info=True)
                exit(1)
                
    return num_prices


def last_days(database: postgres.PostgresClient, regions: list, start_time: datetime, end_time: datetime) -> int:
    """
    Retrieves and inserts spot prices for the last n days into the database.

    Parameters:
        database (postgres.PostgresClient): The database client object.
        regions (list): The list of AWS regions to retrieve spot prices for.
        days (int): The number of days to retrieve spot prices for.

    Returns:
        int: The number of spot prices inserted into the database.
    """
    num_prices = 0
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = []
        for hour in pd.date_range(start=start_time, end=end_time, freq='H'):
            futures += [executor.submit(insert_spot_prices, database, region, hour) for region in regions]
        
        for future in concurrent.futures.as_completed(futures):
            try:
                item_count = future.result()
                num_prices += item_count
                logger.info(f"{item_count} spot prices inserted into the database.")
            except Exception as e:
                logger.error(f"An error occurred: {e}", exc_info=True)
                exit(1)
                
    return num_prices


if __name__ == "__main__":
    logger.info(f"Starting execution at {datetime.now()}")
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--start", type=str, help="start time in format YYYY-MM-DD-HH. Required if -e (--end) is used.")
    parser.add_argument("-e", "--end", type=str, help="end time in format YYYY-MM-DD-HH")
    parser.add_argument("-l", "--local", action="store_true", help="store data locally instead of in the database")
    args = parser.parse_args()

    if not args.local:
        logger.info("Using database storage...")
        load_dotenv()
        rds_host = str(os.getenv('RDS_HOST'))
        user_name = str(os.getenv('USER_NAME'))
        password = str(os.getenv('PASSWORD'))
        db_name = str(os.getenv('DB_NAME'))
        storage = postgres.PostgresClient(rds_host, user_name, password, db_name, logger)
    else:
        logger.info("Using local storage...")
        storage = local.LocalStorage("/home/alvarodefrancisco/beca/spot_data", logger)
    
    logger.info("Getting available AWS regions...")
    regions = aws_data.get_regions()
    # regions = ['us-east-1']
    logger.info(f"Got the following regions: {regions}")
    
    # parses the dates. if no dates are given, the last hour function is used
    start_time, end_time = None, None
    if args.start and args.end:
        start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")
        end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")
    elif args.end:
        raise ValueError("Start time required if end time is given")
    else:
        start_time = datetime.now()
        end_time = start_time         
          
    if start_time and end_time:  
        last_days(storage, regions, start_time, end_time)    
    else:
        last_hour(storage, regions)
        
    exit(0)