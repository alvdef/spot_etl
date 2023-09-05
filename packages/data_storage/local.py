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
        self.logger = logger
        if not os.path.exists(location):
            os.makedirs(location)
            self.logger.info(f"Directory did not exist. Created local storage directory: {location}")
        else:
            self.logger.info(f"Using local storage directory: {location}")
        
        self.location = location

   
    def get_instance_os(self, availability_zone: str, start_time: datetime, end_time: datetime) -> 'list[tuple]':
        region = availability_zone[:-1]
        # al ser un set no se repiten los valores
        tuples = set()
               
        try:
            date_range = pd.date_range(start=start_time, end=end_time, freq='D')
            
            for date in date_range:
                date_str = date.date().strftime('%Y-%m-%d')
                file_name = f"spot_{date_str}_{region}.csv"
                file_path = os.path.join(self.location, file_name)
                
                with open(file_path, 'r') as f:
                    reader = csv.reader(f)
                    for row in reader:
                        if len(row) == 7:
                            timestamp = datetime.strptime(row[6], '%Y-%m-%d %H:%M:%S')
                            if row[0] == region and row[1] == availability_zone[-1] and start_time <= timestamp < end_time:
                                # (reg, az, instance_type, product_description, ret_timestamp)
                                tuple = (row[0], row[1], row[2], row[3], row[6])
                                tuples.add(tuple)
        
        except Exception as e:
            self.logger.error(f"Error retrieving data: {e}", exc_info=True)
            return None
        
        if tuples:
            self.logger.info(f"Retrieved {len(tuples)} prices from local \t({start_time} -- {end_time}) \tav_zone: {availability_zone}")
        
        return list(tuples)
    
    
    def insert_price_array(self, region: str, spot_array: list) -> int:
        for spot_price in spot_array:
            tuple = self.cast_spot_tuple_format(spot_price)
            if tuple:
                try:              
                    date_str = tuple[6].date().strftime('%Y-%m-%d')
                    file_name = f"spot_{date_str}_{region}.csv"
                    file_path = os.path.join(self.location, file_name)

                    with open(file_path, 'a') as f:
                        writer = csv.writer(f)
                        writer.writerow(tuple)
                except Exception as e:
                    self.logger.error(f"Error writing spot price to file: {e}", exc_info=True)
                    return None
            else:
                self.logger.error(f"Invalid spot price tuple format: {tuple}", exc_info=True)
                return None
        
        self.logger.info(f"Inserted {len(spot_array)} spot prices into file {file_name}")
        return len(spot_array)


    def get_prices(self, region: str = None, av_zone: str = None, instance_type: str = None, product_description: str = None, 
                       spot_price: float = None, price_timestamp: 'tuple[datetime, datetime]' = None, 
                       retrieval_timestamp: 'tuple[datetime, datetime]' = None) -> 'list[tuple]':
        tuples = []      
        try:
            # creamos un patron regex para leer los ficheros que nos interesan (spot_{region}_{ret_date}.csv)
            patterns = self.regex_filename(region, retrieval_timestamp)
            # TODO: dar solucion a que start sea None
            if not patterns:
                self.logger.error(f"Invalid retrieval timestamp: {retrieval_timestamp}", exc_info=True)
                return []

            # para todos los archivos del directorio nos quedamos con los que cumplen el regex
            file_names = os.listdir(self.location)
            filtered_file_names = [name for name in file_names for pattern in patterns if re.match(pattern, name)]

            for file_name in filtered_file_names:
                file_path = os.path.join(self.location, file_name)
                
                with open(file_path, 'r') as f:
                    reader = csv.reader(f)
                    for row in reader:
                        if len(row) == 7:
                            sp = float(row[4])
                            pt = datetime.strptime(row[5], '%Y-%m-%d %H:%M:%S')
                            rt = datetime.strptime(row[6], '%Y-%m-%d %H:%M:%S')
                            
                            # para cada linea comprobamos que el param no sea none o que el valor de la linea sea igual al param
                            if (not region or row[0] == region) and \
                            (not av_zone or row[1] == av_zone) and \
                            (not instance_type or row[2] == instance_type) and \
                            (not product_description or row[3] == product_description) and \
                            (not spot_price or sp == spot_price) and \
                            (not price_timestamp or price_timestamp[0] <= pt < price_timestamp[1]) and \
                            (not retrieval_timestamp or retrieval_timestamp[0] <= rt < retrieval_timestamp[1]):
                                # (reg, az, instance_type, product_description, spot_price, price_timestamp, retrieval_timestamp)
                                tuple = (row[0], row[1], row[2], row[3], sp, pt, rt)
                                tuples.append(tuple)                            
        
        except Exception as e:
            self.logger.error(f"Error retrieving data: {e}", exc_info=True)
            return None
        
        if tuples:
            log_message = f"Retrieved {len(tuples)} prices from local"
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
            if price_timestamp:
                log_message += f"\tprice_timestamp: {price_timestamp}"
            if retrieval_timestamp:
                log_message += f"\tretrieval_timestamp: {retrieval_timestamp}"
            self.logger.info(log_message)
            
        return list(tuples)
        
   
    @staticmethod
    def regex_filename(region: str, retrieval_timestamp: 'tuple[datetime, datetime]') -> 'list[str]':
    
        patterns = []
        start_time, end_time = retrieval_timestamp
        
        if not end_time:
            # si no tiene end_time, cogemos el dia actual
            end_time = datetime.now()
        if not start_time:
            # TODO: mirar soluciones para esto
            return False
        
        # para cada dia entre start y end creamos un patron regex (cada dia es un fichero)
        for date in pd.date_range(start=start_time, end=end_time, freq='D'):
            date_str = date.date().strftime('%Y-%m-%d')
            pattern = r"spot_"
            if region:
                pattern += fr"_{region}"
            else:
                pattern += r"_.*"
            pattern += fr"_{date_str}"
            pattern += r"\.csv$"
            patterns.append(pattern)
    
        return patterns


    @staticmethod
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
        expected_types = [str, str, str, str, float, datetime, datetime]
        try:
            spot_tuple = list(spot_tuple)
            spot_tuple[4] = float(spot_tuple[4])
            spot_tuple[5] = datetime.strptime(spot_tuple[5], '%Y-%m-%d %H:%M:%S')
            spot_tuple[6] = datetime.strptime(spot_tuple[6], '%Y-%m-%d %H:%M:%S')

            # TODO: regex para validar region, availability_zone, instance_type, product_description?
            if len(spot_tuple) == len(expected_types) and len(spot_tuple[1]) == 1 and all(isinstance(item, expected_types[i]) for i, item in enumerate(spot_tuple)):
                return spot_tuple
            else:
                return False
        except:
            return False