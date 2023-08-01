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
import logging
import datetime

from ..packages.data_collection import aws_data
from ..packages.data_storage import local, postgres


def insert_spot_prices(logger, storage, region: str, hours=1) -> int:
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
    ec2_reg = aws_data.AWSRegionClient(logger, region)
    spot_prices = ec2_reg.spot_prices(hours)
    
    return storage.insert_spot_array(region, spot_prices)
    
    
def last_hour(logger, database: postgres.PostgresClient, regions: list) -> int:
    """
    Retrieves and inserts the latest spot prices into the database.

    Parameters:
        logger (logging.Logger): The logger object.
        database (postgres.PostgresClient): The database client object.
        regions (list): The list of AWS regions to retrieve spot prices for.

    Returns:
        int: The number of spot prices inserted into the database.
    """
    num_prices = 0
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = [executor.submit(insert_spot_prices, logger, database, region) for region in regions]
        for future in concurrent.futures.as_completed(futures):
            try:
                item_count = future.result()
                num_prices += item_count
                logger.info(f"{item_count} spot prices inserted into the database.")
            except Exception as e:
                logger.error(f"An error occurred: {e}")
                exit(1)
                
    return num_prices


def last_days(logger, database: postgres.PostgresClient, regions: list, days: int) -> int:
    """
    Retrieves and inserts spot prices for the last n days into the database.

    Parameters:
        logger (logging.Logger): The logger object.
        database (postgres.PostgresClient): The database client object.
        regions (list): The list of AWS regions to retrieve spot prices for.
        days (int): The number of days to retrieve spot prices for.

    Returns:
        int: The number of spot prices inserted into the database.
    """
    num_prices = 0
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = []        
        for hour in range(1, days*24+1):
            futures += [executor.submit(insert_spot_prices, logger, database, region, hour) for region in regions]
        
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
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler("debug.log"),
            # logging.StreamHandler()
        ]
    )
    logger = logging.getLogger()
    logger.info(f"Starting execution at {datetime.datetime.now()}")
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-d", "--days", type=int, nargs='?', help="number of days to retrieve spot prices for")
    parser.add_argument("-l", "--local", action="store_true", help="store data locally instead of in the database")
    args = parser.parse_args()
    logger.info(args)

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
        storage = local.LocalStorage(logger)
    
    logger.info("Getting available AWS regions...")
    regions = aws_data.get_regions()
    logger.info(f"Got the following regions: {regions}")
    
    if args.days is not None:
        if isinstance(args.days, int):
            logger.info(f"Getting spot prices for the last {args.days} days...")
            last_days(logger, storage, regions, args.days)
        else:
            raise ValueError("Invalid number of days")
    else:
        last_hour(logger, storage, regions)