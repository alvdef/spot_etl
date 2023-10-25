import os
import re
import csv
from datetime import datetime
import pandas as pd

from .storage import Storage
from ..empty_logger import empty_logger
from .utils import cast_spot_tuple_format, regex_filename, create_log_message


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
