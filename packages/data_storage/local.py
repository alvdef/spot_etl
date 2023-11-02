import os
import re
import csv
from datetime import datetime
import pandas as pd

from .storage import Storage
from ..empty_logger import empty_logger


class LocalStorage(Storage):
    """
    A class that provides methods to interact with local storage for spot price data.
    """
         
    def __init__(self, location: str, logger = empty_logger) -> None:
        """
        Initializes a LocalStorage object.

        Parameters:
            - location (str): The path to the directory where the local storage is located.
            - logger: An object that provides logging functionality.
        """
        self.log = logger
        if not os.path.exists(location):
            os.makedirs(location)
            self.log.info(f"Directory did not exist. Created local storage directory: {location}")
        else:
            self.log.info(f"Using local storage directory: {location}")
        
        self.location = location

    
    def get_instance_os(self, region: str, start_time: datetime, end_time: datetime) -> 'list[tuple]':
        tuples = set()               
        try:
            for date in pd.date_range(start=start_time, end=end_time, freq='D'):
                date_str = date.date().strftime('%Y-%m-%d')
                file_name = f"spot_{date_str}_{region}.csv"
                file_path = os.path.join(self.location, file_name)
                
                df = pd.read_csv(file_path, parse_dates=['price_timestamp', 'retrieval_timestamp'])
                df = df[(df['region'] == region) & (df['retrieval_timestamp'] >= start_time) & (df['retrieval_timestamp'] < end_time)]
                
                tuples |= set([tuple(x) for x in df[['region', 'av_zone', 'instance_type', 'product_description', 'retrieval_timestamp']].to_numpy()])
        
        except FileNotFoundError as e:
            self.log.warning(f"File not found in get_instance_os({region}, {start_time}, {end_time})")
            return list()
        
        except Exception as e:
            self.log.error(f"Error in get_instance_os({region}, {start_time}, {end_time}): {e}", exc_info=True)
            return None
        
        if tuples:
            self.log.info(f"Retrieved {len(tuples)} prices from local \t({start_time} -- {end_time}) \tregion: {region}")
        
        return list(tuples)    
    
    
    def get_prices(self, region: str = None, av_zone: str = None, instance_type: str = None, product_description: str = None, 
                    spot_price: float = None, price_timestamp: 'tuple[datetime, datetime]' = (None, None), 
                    retrieval_timestamp: 'tuple[datetime, datetime]' = (None, None)) -> 'list[tuple]':
        try:
            # create a regex pattern to match the file names
            patterns = regex_filename(region, retrieval_timestamp)
            if not patterns:
                self.log.error(f"Invalid retrieval timestamp: {retrieval_timestamp}", exc_info=True)
                return []

            # filter the file names based on the regex pattern
            file_paths = [entry.path for entry in os.scandir(self.location) if entry.is_file() and any(re.match(pattern, entry.name) for pattern in patterns)]
            
            tuples = set()
            for file_path in file_paths:
                with open(file_path, 'r') as f:
                    df = pd.read_csv(file_path, parse_dates=['price_timestamp', 'retrieval_timestamp'])
                    
                    if region is not None:
                        df = df[df['region'] == region]
                    if av_zone is not None:
                        df = df[df['av_zone'] == av_zone]
                    if instance_type is not None:
                        df = df[df['instance_type'] == instance_type]
                    if product_description is not None:
                        df = df[df['product_description'] == product_description]
                    if spot_price is not None:
                        df = df[df['spot_price'] == spot_price]
                    if price_timestamp[0] is not None and price_timestamp[1] is not None:
                        df = df[(df['price_timestamp'] >= price_timestamp[0]) & (df['price_timestamp'] < price_timestamp[1])]
                    if retrieval_timestamp[0] is not None and retrieval_timestamp[1] is not None:
                        df = df[(df['retrieval_timestamp'] >= retrieval_timestamp[0]) & (df['retrieval_timestamp'] < retrieval_timestamp[1])]                        
                    
                    tuples |= set([tuple(x) for x in df[['region', 'av_zone', 'instance_type', 'product_description', 'spot_price', 'price_timestamp', 'retrieval_timestamp']].to_numpy()])
        
        except FileNotFoundError as e:
            self.log.warning(f"File not found in get_prices(...)")
            return list()

        except Exception as e:
            self.log.error(f"Error in get_prices({region}): {e}", exc_info=True)
            return None
        
        self.log.info(create_log_message(tuples, region, av_zone, instance_type, product_description, spot_price, price_timestamp, retrieval_timestamp))        
            
        return list(tuples)
    
    
    def insert_spot_prices(self, region: str, spot_array: list) -> int:
        spot_array = [cast_spot_tuple_format(spot_tuple) for spot_tuple in spot_array]
        
        if not spot_array:
            return 0

        try:
            date_str = spot_array[0][6].date().strftime('%Y-%m-%d')
            file_name = f"spot_{date_str}_{region}.csv"
            file_path = os.path.join(self.location, file_name)

            with open(file_path, 'a', newline='') as f:
                writer = csv.writer(f)

                # Add column names if file is empty
                if os.path.getsize(file_path) == 0:
                    writer.writerow(['region', 'av_zone', 'instance_type', 'product_description', 'spot_price', 'price_timestamp', 'retrieval_timestamp'])

                writer.writerows(spot_array)

            self.log.info(f"Inserted {len(spot_array)} prices: {file_name}")
            return len(spot_array)
        
        except Exception as e:
            self.log.error(f"Error in insert_spot_prices({region}): {e}", exc_info=True)
            return None
        
        
    def insert_price_stats(self, stats: 'list[dict]') -> int:
        try:
            file_name = f"spot_stats.csv"
            file_path = os.path.join(self.location, file_name)

            with open(file_path, 'a', newline='') as f:
                writer = csv.writer(f)

                # Add column names if file is empty
                if os.path.getsize(file_path) == 0:
                    writer.writerow(['region', 'instance_type', 'prod_desc', 'num_prices', 'on-demand-spot', 'min', 'max', 'mean', 'median',
                                     'q1', 'q3', 'd1', 'd2', 'd3', 'd4', 'd5', 'd6', 'd7', 'd8', 'd9', 'start_time', 'end_time'])
                writer.writerows(stats)

            length = len(stats)
            self.log.info(f"Inserted {length} stats: {file_name}")
            return length
        
        except Exception as e:
            self.log.error(f"Error writing stats: {e}", exc_info=True)
            return None
    
    
    def insert_retrieval_log(self, log: dict, start_time: datetime, end_time: datetime) -> None:
        try:
            file_name = f"retrieval_logs.csv"
            file_path = os.path.join(self.location, file_name)
            
            with open(file_path, 'a', newline='') as f:
                writer = csv.writer(f)

                # Add column names if file is empty
                if os.path.getsize(file_path) == 0:
                    writer.writerow(['region', 'num_prices', 'num_az', 'num_it', 'start_time', 'end_time'])

                writer.writerow([log['region'], log['num_prices'], log['num_az'], log['num_it'], start_time, end_time])
                        
        except Exception as e:
            self.log.error(f"Error writing retrieval log: {e}", exc_info=True)


    def insert_missing_tuples(self, region: str, tuples: 'list[tuple]') -> int:
        try:
            file_name = f"missing_{region}.csv"
            file_path = os.path.join(self.location, file_name)
            
            with open(file_path, 'a', newline='') as f:
                writer = csv.writer(f)

                # Add column names if file is empty
                if os.path.getsize(file_path) == 0:
                    writer.writerow(['region', 'av_zone', 'instance_type', 'product_description', 'retrieval_timestamp'])

                writer.writerows(tuples)
                        
        except Exception as e:
            self.log.error(f"Error writing retrieval log: {e}", exc_info=True)


from pandas import date_range
from datetime import datetime

def cast_spot_tuple_format(spot_tuple: tuple) -> bool:
    """
    Casts the strings to the required type. Then checks if the given tuple follows the specified format: 
    - region (str): The AWS region where the spot price was observed. (e.g. us-east-1)
    - availability_zone (str): The availability zone where the spot price was observed. (e.g. a)
    - instance_type (str): The type of EC2 instance for which the spot price was observed. (e.g. m5.large)
    - product_description (str): A description of the product associated with the spot price. (e.g. Linux/UNIX)
    - spot_price (float): The spot price observed. (e.g. 0.012345)
    - price_timestamp (datetime): The timestamp when the spot price was observed. (e.g. 2020-01-01 00:00:00)
    - retrieval_timestamp (datetime): The timestamp when the spot price data was retrieved. (e.g. 2020-01-01 00:00:00)

    Parameters:
    - spot_tuple (tuple): A tuple containing the spot instance information.

    Returns:
    - bool: True if the tuple follows the specified format, False otherwise.
    """
    try:
        spot_tuple = list(spot_tuple)  # Convertir la tupla a lista
        spot_tuple[5] = datetime.strptime(spot_tuple[5], '%Y-%m-%d %H:%M:%S')
        spot_tuple[6] = datetime.strptime(spot_tuple[6], '%Y-%m-%d %H:%M:%S')

        return tuple(spot_tuple)  # Convertir la lista modificada de nuevo a tupla
    
    except Exception as e:
        return False


def regex_filename(region: str, retrieval_timestamp: 'tuple[datetime, datetime]') -> 'list[str]':
    """
    Given a region and a retrieval timestamp, returns a list of regex patterns for matching filenames of local data storage files.
    
    Args:
    - region (str): The region for which to retrieve data.
    - retrieval_timestamp (tuple[datetime, datetime]): A tuple containing the start and end timestamps for data retrieval.
    
    Returns:
    - patterns (list[str]): A list of regex patterns for matching filenames of local data storage files.
    """
    start_time, end_time = retrieval_timestamp
    if not end_time or not start_time or end_time < start_time:
        return None
    
    base_pattern = r"spot_"
    patterns = []
    # para cada dia entre start y end creamos un patron regex (cada dia es un fichero)
    for date in date_range(start=start_time, end=end_time, freq='D'):
        date_str = date.date().strftime('%Y-%m-%d')
        pattern = r"spot_" + fr"{date_str}" + fr"_{region}" r"\.csv$" # spot_region_date.csv
        patterns.append(pattern)

    return patterns



def create_log_message(tuples: list, region: str = None, av_zone: str = None, instance_type: str = None, product_description: str = None, 
                        spot_price: float = None, price_timestamp: 'tuple[datetime, datetime]' = (None, None), 
                        retrieval_timestamp: 'tuple[datetime, datetime]' = (None, None)) -> str:
    """
    Creates a log message based on the retrieved prices and other optional parameters.

    Args:
        tuples (list): A list of tuples containing the retrieved prices.
        region (str, optional): The region where the prices were retrieved from. Defaults to None.
        av_zone (str, optional): The availability zone where the prices were retrieved from. Defaults to None.
        instance_type (str, optional): The instance type for which the prices were retrieved. Defaults to None.
        product_description (str, optional): The product description for which the prices were retrieved. Defaults to None.
        spot_price (float, optional): The spot price for the retrieved prices. Defaults to None.
        price_timestamp (tuple[datetime, datetime], optional): A tuple containing the start and end timestamps for the retrieved prices. Defaults to (None, None).
        retrieval_timestamp (tuple[datetime, datetime], optional): A tuple containing the start and end timestamps for the retrieval process. Defaults to (None, None).

    Returns:
        str: A log message containing the number of retrieved prices and other optional parameters.
    """
    if not tuples:
        return "No prices retrieved from local"
    else:
        log_message = f"Got {len(tuples)} prices "
        if region:
            log_message += f"\tregion: {region}"
        if av_zone:
            log_message += f"\tav_zone: {av_zone}"
        if instance_type:
            log_message += f"\tinstance_type: {instance_type}"
        if product_description:
            log_message += f"\tproduct_description: {product_description}"
        if spot_price:
            log_message += f"\tspot_price: {spot_price}"
        if price_timestamp[0] and price_timestamp[1]:
                log_message += f"\tprice_timestamp: {price_timestamp[0].strftime('%Y-%m-%d %H:%M:%S')} - {price_timestamp[1].strftime('%Y-%m-%d %H:%M:%S')}"
        if retrieval_timestamp[0] and retrieval_timestamp[1]:
            log_message += f"\tretrieval_timestamp: {retrieval_timestamp[0].strftime('%Y-%m-%d %H:%M:%S')} - {retrieval_timestamp[1].strftime('%Y-%m-%d %H:%M:%S')}"
    
        return log_message