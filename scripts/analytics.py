import concurrent.futures
import argparse
import os
import logging
from datetime import datetime, timedelta
from dotenv import load_dotenv
import numpy as np
import pytz
from collections import defaultdict

from packages.data_collection import aws_data
from packages.data_storage import local, postgres, storage


DECILE_PERCENTILES = range(10, 100, 10)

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


def group_data(data: list, group_keys: list, value_key: int) -> list:
    grouped_data = defaultdict(list)
    for entry in data:
        group = tuple(entry[key] for key in group_keys)
        value = entry[value_key]
        grouped_data[group].append(value)
    return grouped_data


def calculate_price_stats(region: str, grouped_spot_data: list, grouped_ondemand_data: list, start_time: datetime, end_time: datetime) -> list:
    price_stats = []
    for group, values in grouped_spot_data.items():
        instance_type, prod_desc = group
        num_prices = len(values)
        min_price = np.min(values)
        max_price = np.max(values)
        mean_price = np.mean(values)
        median_price = np.median(values)
        quartiles = np.percentile(values, [25, 75])
        deciles = np.percentile(values, DECILE_PERCENTILES)

        ondemand = grouped_ondemand_data.get((instance_type, prod_desc), 0.0)
        spot_discount = float((ondemand - mean_price) / ondemand) if ondemand else None
        price_stats.append((region, instance_type, prod_desc, num_prices, spot_discount, min_price, max_price, mean_price, median_price, *quartiles, *deciles, start_time, end_time))

    return price_stats

def analyze_stats(get_data_output: tuple, start_time: datetime, end_time: datetime) -> list:
    """
    Analyzes parsed data and returns a list of tuples with statistics about the prices of instances. Also stores the results in the database.

    Args:
    - get_data_out (Tuple): A tuple containing the output of the function get_data. Specific for each task.
    - start_time (datetime): The start time of the analysis.
    - end_time (datetime): The end time of the analysis.

    Returns:
    - List[Tuple]: A list of tuples with the following information:
        - region (str): The region analyzed.
        - instance_type (str): The type of instance.
        - prod_desc (str): The product description.
        - num_prices (int): The number of prices analyzed.
        - ondemand_spot (float): The difference between the on-demand price and the spot price.
        - min (float): The minimum price.
        - max (float): The maximum price.
        - mean (float): The mean price.
        - median (float): The median price.
        - quartiles (Tuple[float, float]): The 25th and 75th percentiles.
        - deciles (Tuple[float, ..., float]): The 10th, 20th, ..., 90th percentiles.
        - start_time (datetime): The start time of the analysis.
        - end_time (datetime): The end time of the analysis.
    """
    region, spot_data, ondemand_data = get_data_output
   
    # indice 3: instance_type, indice 4: prod_desc, indice 5: spot_price
    grouped_spot_data = group_data(spot_data, [3, 4], 5)
    # indice 1 instace_type, indice 2: prod_desc, indice 3: ondemand_price
    grouped_ondemand_data = group_data(ondemand_data, [1, 2], 3)

    price_stats = calculate_price_stats(region, grouped_spot_data, grouped_ondemand_data, start_time, end_time)

    return price_stats


def calculate_price_frequency(region: str, grouped_data: list, start_time: datetime, end_time: datetime) -> list:
    price_freq = list()
    for group, values in grouped_data.items():
        av_zone, instance_type, prod_desc = group
        num_variations = len(values)
        
        if num_variations > 1:
            timestamps = sorted(values)
            time_diff = [(timestamps[i] - timestamps[i - 1]).total_seconds()/60 for i in range(1, num_variations)]
            min_time = min(time_diff)
            max_time = max(time_diff)
            mean_time = sum(time_diff) / len(time_diff)
        else:
            min_time = max_time = mean_time = 0
        
        price_freq.append((region, av_zone, instance_type, prod_desc, num_variations, min_time, max_time, mean_time, start_time, end_time))

    return price_freq


def analyze_frequency(get_data_out: tuple, start_time: datetime, end_time: datetime) -> 'list[tuple]':
    
    region, spot_data, _ = get_data_out 
    grouped_data = group_data(spot_data, [2, 3, 4], 6)
    
    price_frequency = calculate_price_frequency(region, grouped_data, start_time, end_time)
    
    return price_frequency


def get_function(task: str, storage: storage.Storage()) -> 'tuple[function, function]':
    """
    Returns the function to execute based on the task provided.

    Args:
    - task (str): The task to execute. Either "retrieve" or "complete".

    Returns:
    - function: The function to execute.
    - function: The method to store the results.
    """
    if   task == "stats":
        return analyze_stats, storage.insert_price_stats
    elif task == "frequency":
        return analyze_frequency, storage.insert_price_frequency
    else:
        raise ValueError(f"Invalid task: {task}")


def get_data(task_name: str, region: str, retrieval_timestamp: 'tuple[datetime, datetime]') -> 'tuple[list, list, str]':
    storage = postgres.PostgresClient(get_logger())
    spot_prices = storage.get_spot_prices(region=region, retrieval_timestamp=retrieval_timestamp)
    if task_name == "stats":
        on_demand_prices = storage.get_on_demand_prices(region=region)
    else:
        on_demand_prices = None
        
    return region, spot_prices, on_demand_prices
    

def main(task_name: str, start_time: datetime or bool, end_time: datetime or bool, storage: storage.Storage() = None) -> bool:
    """
    This function calculates and stores the price statistics for the specified time range and storage type.

    Args:
    - storage (storage.Storage): The storage to check. Either "database" or "local".
    - start_time (datetime): The start time to check from.
    - end_time (datetime): The end time to check until.

    Returns:
    - bool: True if the calculations are completed successfully. False otherwise.
    """
    logger = get_logger()
    logger.info(f"Starting execution at {datetime.now()}")    
    
    if not start_time and not end_time:
        start_time = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=2)
        end_time = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)

    logger.info(f"Generating stats for prices from {start_time} to {end_time}")
    
    load_dotenv()
    tz = pytz.timezone(str(os.getenv('TIMEZONE')))
    start_time = tz.localize(start_time)
    end_time = tz.localize(end_time)
    
    try:
        if not storage:    
            storage = postgres.PostgresClient(logger)
        
        regions = aws_data.get_regions()
        # regions = ['us-east-1']
        logger.info(f"Got the following regions: {regions}")
        
        tasks = get_function(task_name, storage)
        
        
        num_stats = 0
        with concurrent.futures.ThreadPoolExecutor() as thread_executor, concurrent.futures.ProcessPoolExecutor() as process_executor:
            thread_futures = [thread_executor.submit(get_data, task_name, region, (start_time, end_time)) for region in regions]
            process_futures = []
            for thread_future in concurrent.futures.as_completed(thread_futures):
                logger.info(f"Got data for {thread_future.result()[0]}. Starting analysis.")
                process_futures.append(process_executor.submit(tasks[0], thread_future.result(), start_time, end_time))

        for process_future in concurrent.futures.as_completed(process_futures):
            num_stats += tasks[1](process_future.result())
        
        logger.info(f"Inserted {num_stats} analytics for {len(regions)} regions.")
        return f"Inserted {num_stats} analytics for {len(regions)} regions."

    except Exception as e:
        logger.error(f"An error occurred in main: {e}", exc_info=True)
        return False
    

if __name__ == "__main__":   
    logger = get_logger()
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--start", type=str, help="start time in format YYYY-MM-DD-HH")
    parser.add_argument("-e", "--end", type=str, help="end time in format YYYY-MM-DD-HH")    
    parser.add_argument("-l", "--local", type=str, help="check local storage instead of database")
    parser.add_argument("-t", "--task", type=str, default="stats", help="the task that will be run. Either 'stats' or 'frequency'")
    args = parser.parse_args()

    if args.start is None or args.end is None:
        logger.error("Start and end times must be provided")
        exit(1)
    
    start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")
    end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")

    if args.local:
        storage = local.LocalStorage(args.local, logger)
    else:
        storage = postgres.PostgresClient(logger)
    
    if not main(start_time, end_time, args.task, storage):  
        # main returned False -> something went wrong
        exit(1)
    
    # everything went well
    exit(0)