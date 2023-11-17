from datetime import datetime

class Storage():  
    """ Abstract class for data storage. All data storage classes should inherit from this class.
    """
    def get_spot_prices(self, region: str = None, av_zone: str = None, instance_type: str = None, product_description: str = None, 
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
            - id(str): Id of the price in the database.
            - region (str): The AWS region where the spot price was observed. (e.g. us-east-1)
            - availability_zone (str): The availability zone where the spot price was observed. (e.g. a)
            - instance_type (str): The type of EC2 instance for which the spot price was observed. (e.g. m5.large)
            - product_description (str): A description of the product associated with the spot price. (e.g. Linux/UNIX)
            - spot_price (float): The spot price observed. (e.g. 0.012345)
            - price_timestamp (datetime): The timestamp when the spot price was observed. (e.g. 2020-01-01 00:00:00)
            - retrieval_timestamp (datetime): The timestamp when the spot price data was retrieved. (e.g. 2020-01-01 00:00:00)
        """
        pass
    
    def get_on_demand_prices(self, region: str = None, instance_type: str = None, product_description: str = None, 
                   spot_price: float = None) -> 'list[tuple]':
        """ Retrieves on-demand price data from the data storage. If None is passed for any of the parameters, that parameter is ignored.
        The data is returned as a list of tuples, where each tuple represents a row in the data storage.
        
        Parameters:
        - region (str): The AWS region where the price was observed. (e.g. us-east-1)
        - instance_type (str): The type of EC2 instance for which the price was observed. (e.g. m5.large)
        - product_description (str): A description of the product associated with the price. (e.g. Linux/UNIX)
        - spot_price (float): The price observed. (e.g. 0.012345)
        
        Returns:
        - list[tuple]: A list of tuples containing the retrieved data. Each tuple contains the following fields:
            - id(str): Id of the price in the database.
            - region (str): The AWS region where the price was observed. (e.g. us-east-1)
            - instance_type (str): The type of EC2 instance for which the price was observed. (e.g. m5.large)
            - product_description (str): A description of the product associated with the price. (e.g. Linux/UNIX)
            - spot_price (float): The spot price observed. (e.g. 0.012345)
        """
        pass
        
    def get_regions_av_zones(self) -> 'tuple[list, list]':
        """ Retrieves the list of regions and availability zones from the data storage for both on-demand and spot prices.
        
        Returns:
        - list(tuple): A list of tuples containing the regions and availability zones for spot prices.
        - list(tuple): A list of tuples containing the regions for on-demand prices.
        """
        pass
    
    def get_spot_price_curation(self, start: datetime) -> 'tuple[list, list]':
        """ Gets two lists of prices, the prices that correspond to the last hour (start-1h) and the prices that were retreived
        between start and start+1h. This two sets of prices can be merged to determine all the prices for start-start+1h.
        
        Parameters:
        - start (datetime): The timestamp for which the retreival_timestamp will be determined
        
        Returns
        - last_prices(list): list of (id, region, av_zone, instance_type, product_description) tuples. These are the prices
        that were just retreived.
        - previous_prices(list): list of (id, region, av_zone, instance_type, product_description) tuples. These prices were
        already in the database and have a retreival_timestamp assigned.        
        """
        pass
    
    def get_non_existent_prices(self, spot: bool, region: str=None) -> 'list[tuple]':
        """ Returns a list of prices that could not be retrieved from the AWS EC2 price api. It is assumed that those
        do not exist.

        Parameters:
        - spot (bool): Whether to fetch the non existent spot prices or the on-demand prices.
        - region (str): Region to get the non exitent tuples from. Can be None.
        
        Returns:
        - non_existent_prices(list): list of prices that could not be retreived using the AWS EC2 api.
        """        
        pass
        
    def insert_non_existent_prices(self, prices: 'list[tuple]', spot: bool) -> int:
        """ Inserts a list of prices that could not be retreived from the AWS EC2 price api.
        
        Parameters:
        - prices (list): list of tuples to insert.
        - spot (bool): whether the prices are spot or on-demand.

        Returns:
        - num_tuples(int): number of tuples that were inserted into the database.
        """
        pass
    
    def insert_on_demand_prices(self, prices: 'list[tuple]') -> int:
        """ Inserts a list of on-demand prices into the database.
        
        Parameters:
        - prices (list[tuple]): A list of tuples, where each tuple contains the following elements:
            - region (str): The AWS region where for the price. (e.g. us-east-1)
            - instance_type (str): The type of EC2 instance for which the price. (e.g. m5.large)
            - product_description (str): A description of the product associated with the price. (e.g. Linux/UNIX)
            - price (float): The on-demand price for that instance
        
        Returns:
        - num_prices(int): number of prices that were inserted into the database.
        """
        pass
    
    def insert_curated_ids(self, ids: 'list[int]', timestamp: datetime) -> int:
        """ Associates "timestamp" with the list of ids.
        
        Parameters:
        - ids (list[int]): ids of spot_prices that have to be associated with a retreival_timestamp.
        - timestamp (datetime): timestamp to be associated with each price (retreival_timestamp).
        
        Returns:
        - num_rows(int): number of rows that were inserted into the database.
        """
        pass
    
    def insert_spot_prices(self, region: str, spot_array: 'list[tuple]') -> int:
        """ Inserts a list of spot price data into the database.
        Accepts prices with and without retrieval timestamp.
        
        Parameters:
        - region (str): The name of the region where the spot price data was observed. (e.g. us-east-1)
        - spot_array (list[tuple]): A list of tuples, where each tuple contains the following elements:
            - region (str): The AWS region where the spot price was observed. (e.g. us-east-1)
            - availability_zone (str): The availability zone where the spot price was observed. (e.g. a)
            - instance_type (str): The type of EC2 instance for which the spot price was observed. (e.g. m5.large)
            - product_description (str): A description of the product associated with the spot price. (e.g. Linux/UNIX)
            - spot_price (float): The spot price observed. (e.g. 0.012345)
            - price_timestamp (datetime): The timestamp when the spot price was observed. (e.g. 2020-01-01 00:00:00)
            - (optional)retrieval_timestamp (datetime): The timestamp when the spot price data was retrieved. (e.g. 2020-01-01 00:00:00)
        
        Returns:
        - int: The number of rows inserted if the data was successfully inserted. None if an error occurred.
        """
        pass
    
    def insert_price_stats(self, stats: 'list[tuple]') -> 'tuple[str, int]':
        """ Inserts the statistics generated for a group of prices. 

        Parameters:
        WARNING: quartiles and deciles should be unziped, so that each quartile and decile is an element of the tuple. 
        - stats (list[tuple]): A list containing the statistics generated for a group of prices. Each tuple in the list should have the following structure:
            - region (str): The region where the prices were collected.
            - instance_type (str): The type of instance for which the prices were collected.
            - prod_desc (str): The product description for which the prices were collected.
            - num_prices (int): The total number of prices collected.
            - spot_discount (str): A string indicating whether the prices were collected for on-demand or spot instances.
            - min (float): The minimum price collected.
            - max (float): The maximum price collected.
            - mean (float): The mean price collected.
            - median (float): The median price collected.
            - quartiles (float): A tuple containing the first, second and third quartiles of the prices collected.
            - deciles (float): A tuple containing the first, second, ..., ninth deciles of the prices collected.
            - start_time (datetime): The start time of the period for which the prices were collected.
            - end_time (datetime): The end time of the period for which the prices were collected.

        Returns:
        - str: The region where the prices were collected.
        - int: The number of rows inserted if the data was successfully inserted. None if an error occurred.
        """
        pass
    
    def insert_price_frequency(self, stats: 'list[tuple]') -> int:
        """ Inserts the frequency of prices generated for a group of prices.
        
        Parameters:
        - stats (list[tuple]): A list containing the frequency of prices generated for a group of prices. Each tuple in the list should have the following structure:
            - region (str): The region where the prices were collected.
            - av_zone (str): The availability zone where the prices were collected.
            - instance_type (str): The type of instance for which the prices were collected.
            - prod_desc (str): The product description for which the prices were collected.
            - num_variations (int): The number of different prices collected.
            - min_time (float): The minimum time between two consecutive prices.
            - max_time (float): The maximum time between two consecutive prices.
            - mean_time (float): The mean time between two consecutive prices.
            - start_time (datetime): The start time of the period for which the prices were collected.
            - end_time (datetime): The end time of the period for which the prices were collected.
        """
        pass

    
    def insert_retrieval_log(self, log: dict, start_time: datetime, end_time: datetime) -> None:
        """ Writes the retrieval log to the database relative to one region. This include a register for each region's number of insertions, 
        new prices, availability zones and instance types. The log includes the starting and ending timestamp of the session.
        
        Parameters:
        - log (dict): A dictionary containing the retrieval log. 
            - region (str): The name of the region where the spot price data was observed. (e.g. us-east-1)
            - num_insertions (int): The number of rows inserted into the database.
            - num_new_prices (int): The number of new spot prices inserted into the database.
            - num_az (int): The number of availability zones in the region.
            - num_instance_types (int): The number of instance types in the region.
        - start_time (datetime): The start time of the retrieval.
        - end_time (datetime): The end time of the retrieval.
        """
        pass
    
    
    def insert_missing_spot_prices_log(self, region: str, stats: dict, start_time: datetime, end_time: datetime) -> None:
        """ Writes the missing spot prices log to the database relative to one region. This include a register for each region's number of insertions,
        the nº of missing prices and the % of missing prices. The log includes the starting and ending timestamp of the session as well as the insertion
        timestamp.
        
        Parameters:
        - region (str): The name of the region where the spot price data was observed. (e.g. us-east-1)
        - stats (dict): A dictionary containing the missing spot prices log.
            - num_insertions (int): The number of rows inserted into the database.
            - num_missing_prices (int): The number of missing spot prices.
            - missing_prices_percentage (float): The percentage of missing spot prices.
        - start_time (datetime): The start time of the retrieval price control.
        - end_time (datetime): The end time of the retrieval price control.
        """
        pass


def get_regions(storage: Storage, on_demand: bool = False) -> 'list[str]':
    spot_az, demand_reg = storage.get_regions_av_zones()
    
    if on_demand:
        regions = [region[0] for region in demand_reg]
    else:
        for region, av_zone in spot_az:
            regions[region].append(av_zone)
    
    return regions


