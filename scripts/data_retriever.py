import concurrent.futures
import argparse
import os
import logging
from datetime import datetime, timedelta
from dotenv import load_dotenv
from pandas import date_range
import pytz

from packages.data_collection import aws_data
from packages.data_storage import local, postgres, storage
from packages.empty_logger import empty_logger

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

def retrieval_on_demand(storage, regions: list, logger):
    on_demand_prices = aws_data.on_demand_prices(regions, logger)
    logger.info(f"Retrieved {len(on_demand_prices)} on demand prices. Inserting into database.")
    storage.insert_on_demand_prices(on_demand_prices)
    
    return len(on_demand_prices)


def region_retrieval_spot(region: str, start_time: datetime, end_time: datetime, logger=empty_logger.EmptyLogger()) -> 'tuple[str, list, dict]':
    """
    Retrieves spot prices for a given region and time range.

    Parameters:
    - region (str): The AWS region to retrieve spot prices for.
    - start_time (datetime): The start time of the time range to retrieve spot prices for.
    - end_time (datetime): The end time of the time range to retrieve spot prices for.
    - logger (Optional): An optional logger object to log errors to. Defaults to empty_logger.EmptyLogger().

    Returns:
        A tuple containing the region name, a list of spot prices, and a dictionary of statistics.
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


def complete_data(storage: storage.Storage, timestamp: datetime, logger=empty_logger.EmptyLogger()) -> None:
    try:
        # necesito descartar los duplicados que pertenecen a previous_prices
        last_prices, previous_prices = storage.get_spot_price_curation(timestamp)
        
        last_prices_tuples = set((p[1:4]) for p in last_prices)
        filtered_previous = [price for price in previous_prices if (price[1:4] not in last_prices_tuples)]

        combined_prices = last_prices + filtered_previous
        combined_ids = [price[0] for price in combined_prices]
        
        num = storage.insert_curated_ids(combined_ids, timestamp)
        return num
    
    except Exception as e:
        logger.error(f"An error occurred in complete_data: {e}", exc_info=True)
        return False
  

def main(start_time: datetime or bool, end_time: datetime or bool, on_demand: bool = False, storage: storage.Storage() = None) -> str or bool:
    """
    Retrieve spot prices for a given time range and store them in a database.

    Parameters:
    - start_time (datetime or bool): Start time of the time range to retrieve spot prices from. If False, defaults to one hour ago.
    - end_time (datetime or bool): End time of the time range to retrieve spot prices from. If False, defaults to now.
    - storage (Storage): Storage object to store the retrieved spot prices. If None, defaults to a PostgresClient object.

    Returns:
    - str or bool: A string with the number of retrieved spot prices and the time range, or False if an error occurred.
    """
    logger = get_logger()
    logger.info(f"Starting execution at {datetime.now()}")
   
    if not start_time and not end_time:
        start_time = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=2)
        end_time = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
    elif start_time and end_time:
        start_time = start_time.replace(minute=0, second=0, microsecond=0)
        end_time = end_time.replace(minute=0, second=0, microsecond=0)

    if not storage:    
        storage = postgres.PostgresClient(logger)
    
    try:
        regions = aws_data.get_regions()
        logger.info(f"Got the following regions: {regions}")
        
        msg = ""
        if on_demand:
            logger.info("Retrieving on demand prices")
            num_prices = retrieval_on_demand(storage, regions, logger)
            msg = f"Retrieved {num_prices} on demand prices."
        
        else:
            load_dotenv()
            tz = pytz.timezone(str(os.getenv('TIMEZONE')))
            start_time = tz.localize(start_time)
            end_time = tz.localize(end_time)
            logger.info(f"Retrieving spot prices from {start_time} to {end_time}")
            
            new_prices = 0
            with concurrent.futures.ThreadPoolExecutor() as exec:
                futures = [exec.submit(region_retrieval_spot, region, start_time, end_time, logger) for region in regions]
                          
            for future in concurrent.futures.as_completed(futures):
                region, spot_prices, reg_stats = future.result()
                new_prices += storage.insert_spot_prices(region, spot_prices)   
                storage.insert_retrieval_log(reg_stats, start_time, end_time)      
                
            logger.info(f"Retrieved {new_prices} prices from {start_time} to {end_time}")
            total_prices = 0
            for timestamp in date_range(start=start_time, end=end_time, freq='H'):
                timestamp = timestamp.astimezone(pytz.utc)
                logger.info(f"Completing data for {timestamp}")
                total_prices += complete_data(storage, timestamp, logger)
            
            msg = f"For {len(regions)} regions, retrieved {new_prices} prices from {start_time} to {end_time}. Total prices (including previous) = {total_prices}."
            
        logger.info(msg)
        return msg
            
    except Exception as e:  
        logger.error(f"Error on main: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    logger = get_logger()
    logger.info(f"Starting execution at {datetime.now()}")
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--start", type=str, help="start time in format YYYY-MM-DD-HH. Required if -e (--end) is used.")
    parser.add_argument("-e", "--end", type=str, help="end time in format YYYY-MM-DD-HH")
    parser.add_argument("-l", "--local", type=str, help="check local storage instead of database")
    parser.add_argument("-od", "--ondemand", type=bool, default=False, help="retreives on demand prices instead")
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
    
    if not main(start_time, end_time, args.on_demand, storage):  
        # main returned False -> something went wrong
        exit(1)
    
    # everything went well
    exit(0)
    
    