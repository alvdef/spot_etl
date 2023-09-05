from datetime import datetime

class Storage():  
    """ Abstract class for data storage. All data storage classes should inherit from this class.
    """
    def get_prices(self, region: str = None, av_zone: str = None, instance_type: str = None, product_description: str = None, 
                   spot_price: float = None, price_timestamp: 'tuple[datetime, datetime]' = None, 
                   retrieval_timestamp: 'tuple[datetime, datetime]' = None) -> 'list[tuple]':
        """ Retrieves spot price data from the data storage. If None is passed for any of the parameters, that parameter is ignored. 
        The data is returned as a list of tuples, where each tuple represents a row in the data storage.

        Parameters:
            - region (str): The AWS region where the spot price was observed. (e.g. us-east-1)
            - availability_zone (str): The availability zone where the spot price was observed. (e.g. a)
            - instance_type (str): The type of EC2 instance for which the spot price was observed. (e.g. m5.large)
            - product_description (str): A description of the product associated with the spot price. (e.g. Linux/UNIX)
            - spot_price (float): The spot price observed. (e.g. 0.012345)
            - price_timestamp (tuple[datetime, datetime]): The timestamp when the spot price was observed. (e.g. 2020-01-01 00:00:00). First element is the start time, second element is the end time.
            - retreival_timestamp (tuple[datetime, datetime]): The timestamp when the spot price data was retrieved. (e.g. 2020-01-01 00:00:00). First element is the start time, second element is the end time.

        Returns:
            - list[tuple]: A list of tuples containing the retrieved data. Each tuple contains the following fields:
                - region (str): The AWS region where the spot price was observed. (e.g. us-east-1)
                - availability_zone (str): The availability zone where the spot price was observed. (e.g. a)
                - instance_type (str): The type of EC2 instance for which the spot price was observed. (e.g. m5.large)
                - product_description (str): A description of the product associated with the spot price. (e.g. Linux/UNIX)
                - spot_price (float): The spot price observed. (e.g. 0.012345)
                - price_timestamp (datetime): The timestamp when the spot price was observed. (e.g. 2020-01-01 00:00:00)
                - retrieval_timestamp (datetime): The timestamp when the spot price data was retrieved. (e.g. 2020-01-01 00:00:00)
        """
        pass
    
    def get_instance_os(self, availability_zone: str, start_time: datetime, end_time: datetime) -> 'list[tuple]':
        """ Used to get the different combinations of instances/os for a given availability zone and time range.
        WARNING: start_time <= timestamp < end_time
        
        Args:
            - availability_zone (str): The name of the availability zone to retrieve data for. Format: region-letter (e.g. us-east-1a)
            - start_time (datetime): The start time of the time range to retrieve data for. (e.g. 2020-01-01 00:00:00)
            - end_time (datetime): The end time of the time range to retrieve data for. (e.g. 2020-01-01 00:00:00)
            
        Returns:
            - list[tuple]: A list of tuples containing the retrieved data. Each tuple contains the following fields:
                - region (str): The AWS region where the spot price was observed. (e.g. us-east-1)
                - availability_zone (str): The availability zone where the spot price was observed. (e.g. a)
                - instance_type (str): The type of EC2 instance for which the spot price was observed. (e.g. m5.large)
                - product_description (str): A description of the product associated with the spot price. (e.g. Linux/UNIX)
        """
        pass
    
    
    def insert_price_array(self, region: str, price_array: list) -> int:
        """
        Inserts a list of spot price data into the database.
        
        Args:
        - region (str): The name of the region where the spot price data was observed. (e.g. us-east-1)
        - spot_array (list[tuple]): A list of tuples, where each tuple contains the following elements:
            - region (str): The AWS region where the spot price was observed. (e.g. us-east-1)
            - availability_zone (str): The availability zone where the spot price was observed. (e.g. a)
            - instance_type (str): The type of EC2 instance for which the spot price was observed. (e.g. m5.large)
            - product_description (str): A description of the product associated with the spot price. (e.g. Linux/UNIX)
            - spot_price (float): The spot price observed. (e.g. 0.012345)
            - price_timestamp (datetime): The timestamp when the spot price was observed. (e.g. 2020-01-01 00:00:00)
            - retrieval_timestamp (datetime): The timestamp when the spot price data was retrieved. (e.g. 2020-01-01 00:00:00)
        
        Returns:
        - int: The number of rows inserted if the data was successfully inserted. None if an error occurred.
        """
        pass
    