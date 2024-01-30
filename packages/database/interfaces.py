from typing import Dict, List, Optional, Tuple, Union
from abc import abstractmethod, ABC
from logging import Logger

from numpy import double
from packages.empty_logger.empty_logger import EmptyLogger
from datetime import datetime


class AbstractSpotStorage(ABC):
    def __init__(self, logger=EmptyLogger()) -> None:
        """
        Initializes a new postgres connection object with the given connection parameters.

        Parameters:
        - logger: An instance of a logger object to use for logging.
        """
        pass

    @abstractmethod
    def get_last_price(
        self,
    ) -> Tuple[int, str, str, str, str, double, datetime, datetime]:
        """Retrieves a price of the last batch of timestamps from the data storage.

        Returns:
        - tuple: A tuple containing the following fields:
            - id(str): Id of the price in the database.
            - region (str): The AWS region where the spot price was observed. (e.g. us-east-1)
            - availability_zone (str): The availability zone where the spot price was observed. (e.g. a)
            - instance_type (str): The type of EC2 instance for which the spot price was observed. (e.g. m5.large)
            - product_description (str): A description of the product associated with the spot price. (e.g. Linux/UNIX)
            - spot_price (float): The spot price observed. (e.g. 0.012345)
            - price_timestamp (datetime): The timestamp when the spot price was observed. (e.g. 2020-01-01 00:00:00)
            - retrieval_timestamp (datetime): The timestamp when the spot price data was retrieved. (e.g. 2020-01-01 00:00:00)
        """

    @abstractmethod
    def get_spot_prices(
        self,
        region: Optional[str] = None,
        av_zone: Optional[str] = None,
        instance_type: Optional[str] = None,
        product_description: Optional[str] = None,
        spot_price: Optional[float] = None,
        price_timestamp: Optional[Tuple[datetime, datetime]] = None,
        retrieval_timestamp: Optional[Tuple[datetime, datetime]] = None,
    ) -> List[Tuple[int, str, str, str, str, double, datetime, datetime]]:
        """Retrieves spot price data from the data storage. If None is passed for any of the parameters, that parameter is ignored.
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

    @abstractmethod
    def get_on_demand_prices(
        self,
        region: Optional[str] = None,
        instance_type: Optional[str] = None,
        product_description: Optional[str] = None,
        spot_price: Optional[float] = None,
    ) -> List[Tuple[int, str, str, str, double]]:
        """Retrieves on-demand price data from the data storage. If None is passed for any of the parameters, that parameter is ignored.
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

    @abstractmethod
    def get_spot_price_curation(
        self, start: datetime
    ) -> List[Tuple[int, str, str, str, str, datetime]]:
        """Gets the prices that were retreived between start and start+1h. Those are the prices that will be curated.

        Parameters:
        - start (datetime): The timestamp for which the retreival_timestamp will be determined

        Returns
        - last_prices(list): list of (id, region, av_zone, instance_type, product_description) tuples. These are the prices
        that were just retreived.
        """
        pass

    @abstractmethod
    def get_non_existent_prices(
        self, spot: bool, region: Optional[str] = None
    ) -> List[Tuple]:
        """Returns a list of prices that could not be retrieved from the AWS EC2 price api. It is assumed that those
        do not exist.

        Parameters:
        - spot (bool): Whether to fetch the non existent spot prices or the on-demand prices.
        - region (str): Region to get the non exitent tuples from. Can be None.

        Returns:
        - non_existent_prices(list): list of prices that could not be retreived using the AWS EC2 api.
        """
        pass

    # @abstractmethod
    def insert_non_existent_prices(self, prices: List[Tuple], spot: bool) -> int:
        """Inserts a list of prices that could not be retreived from the AWS EC2 price api.

        Parameters:
        - prices (list): list of tuples to insert.
        - spot (bool): whether the prices are spot or on-demand.

        Returns:
        - num_tuples(int): number of tuples that were inserted into the database.
        """
        pass

    @abstractmethod
    def get_regions(self, spot: Optional[bool] = None) -> List[str]:
        """Retrieves a list of regions for which there are prices in the database.

        Parameters:
        - spot (bool): Whether to fetch the regions for the spot prices or the on-demand prices. Can be None.

        Returns:
        - regions(list): list of regions for which there are prices in the database.
        """
        pass

    @abstractmethod
    def get_region_av_zones(self, region: str) -> List[str]:
        """Retrieves a list of availability zones for which there are prices in the database for the given region.

        Args:
        - region (str): Region to retrieve the availability zones for.

        Returns:
        - list[str]: list of availability zones for which there are prices in the database.
        """
        pass

    @abstractmethod
    def get_all_av_zones(self) -> Dict[str, List[str]]:
        """Retrieves a dictionary of availability zones divided by region for which there are prices in the database.

        Returns:
        - dict[str, list[str]]: dictionary with the regions as keys and the availability zones as values.
        """
        pass

    @abstractmethod
    def get_instance_types(self, spot: bool, region: Optional[str] = None) -> List[str]:
        """Retrieves a list of instance types for which there are prices in the database.

        Args:
        - spot (bool): Whether to fetch the instance types for the spot prices or the on-demand prices.
        - region (str, optional): The region to fetch the instance types. Defaults to None.

        Returns:
        - list[str]: list of instance types for which there are prices in the database.
        """
        pass

    @abstractmethod
    def get_product_descriptions(
        self, spot: bool, region: Optional[str] = None
    ) -> List[str]:
        """Retrieves a list of product descriptions for which there are prices in the database.

        Args:
        - spot (bool): Whether to fetch the product descriptions for the spot prices or the on-demand prices.
        - region (str, optional): The region to fetch the product descriptions. Defaults to None.

        Returns:
        - list[str]: list of product descriptions for which there are prices in the database.
        """
        pass

    @abstractmethod
    def get_num_prices(self, spot: bool, region: Optional[str] = None) -> int:
        """Retrieves the number of prices in the database.

        Args:
        - spot (bool): Whether to fetch the number of spot prices or the on-demand prices.
        - region (str, optional): The region to fetch the number of prices. Defaults to None.

        Returns:
        - int: number of prices in the database.
        """
        pass

    @abstractmethod
    def attributes_one_region(
        self, region: str, spot: bool
    ) -> Dict[str, Union[int, List[str]]]:
        """Retrieves the attributes of one region. Includes number of prices, availability zones, instance types and product descriptions.

        Args:
        - region (str): The region to fetch the attributes for.
        - spot (bool): Whether to fetch the attributes for the spot prices or the on-demand prices.

        Returns:
        - dict[str, int|list[str]]: dictionary containing the attributes of the region.
        """
        pass

    @abstractmethod
    def attributes_all_regions(self, spot: bool) -> Dict[str, Dict]:
        """Retrieves the attributes of all regions. Includes number of prices, availability zones, instance types and product descriptions.

        Args:
        - spot (bool): Whether to fetch the attributes for the spot prices or the on-demand prices.

        Returns:
        - dict[str, dict]: dictionary containing the attributes of all regions.
        """
        pass

    @abstractmethod
    def attributes_general(self, spot: bool) -> Dict[str, List[str]]:
        """Retrieves the attributes of the dataset. Includes regions, instance types and product descriptions.

        Args:
        - spot (bool): Whether to fetch the attributes for the spot prices or the on-demand prices.

        Returns:
        - dict[str, list[str]]: dictionary containing the attributes of the dataset.
        """
        pass

    # @abstractmethod
    def insert_on_demand_prices(self, prices: List[Tuple]) -> int:
        """Inserts a list of on-demand prices into the database.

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

    # @abstractmethod
    def insert_curated_ids(self, ids: List[int], timestamp: datetime) -> int:
        """Associates "timestamp" with the list of ids.

        Parameters:
        - ids (list[int]): ids of spot_prices that have to be associated with a retreival_timestamp.
        - timestamp (datetime): timestamp to be associated with each price (retreival_timestamp).

        Returns:
        - num_rows(int): number of rows that were inserted into the database.
        """
        pass

    # @abstractmethod
    def insert_spot_prices(self, region: str, spot_array: List[Tuple]) -> int:
        """Inserts a list of spot price data into the database.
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

    # @abstractmethod
    def insert_price_stats(self, stats: List[Tuple]) -> Tuple[str, int]:
        """Inserts the statistics generated for a group of prices.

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

    # @abstractmethod
    def insert_price_frequency(self, stats: List[Tuple]) -> int:
        """Inserts the frequency of prices generated for a group of prices.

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

        Returns:
        - int: The number of rows inserted if the data was successfully inserted. None if an error occurred.
        """
        pass

    # @abstractmethod
    def insert_retrieval_log(
        self, task_id: str, log: dict, start_time: datetime, end_time: datetime
    ) -> None:
        """Writes the retrieval log to the database relative to one region. This include a register for each region's number of insertions,
        new prices, availability zones and instance types. The log includes the starting and ending timestamp of the session.

        Parameters:
        - task_id (str): The id of the task that generated the log.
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

    # @abstractmethod
    def insert_non_existent_prices_log(
        self, task_id: str, region: str, stats: dict, start_time: datetime, spot: bool
    ) -> None:
        """Writes the missing spot prices log to the database relative to one region. This include a register for each region's number of insertions,
        the nº of missing prices and the % of missing prices. The log includes the starting and ending timestamp of the session as well as the insertion
        timestamp.

        Parameters:
        - task_id (str): The id of the task that generated the log.
        - region (str): The name of the region where the spot price data was observed. (e.g. us-east-1)
        - stats (dict): A dictionary containing the missing spot prices log.
            - num_insertions (int): The number of rows inserted into the database.
            - num_missing_prices (int): The number of missing spot prices.
            - missing_prices_percentage (float): The percentage of missing spot prices.
        - start_time (datetime): The start time of the retrieval price control.
        - end_time (datetime): The end time of the retrieval price control.
        """
        pass


class AbstractAppStorage(ABC):
    @abstractmethod
    def __init__(self, logger: Logger = EmptyLogger()) -> None:
        """
        Initializes a new postgres connection object with the given connection parameters.

        Parameters:
        - logger: An instance of a logger object to use for logging.
        """
        pass

    @abstractmethod
    def new_task(self, user_id: str, task: str, ip: str) -> str:
        """Creates a new task in the database. Returns the task id.

        Args:
            user_id (str): identifier of the user who created the task
            task (enum): type of task. (e.g. 'retrieval', 'control', 'analysis')
            ip (str): ip address of the user who requested the task

        Returns:
            str: id of the created task
        """
        pass

    @abstractmethod
    def get_task_status(self, user_id: str, task_id: str) -> tuple:
        """Gets the status of a task from the database.

        Args:
            user_id (str): identifier of the user who created the task
            task_id (str): identifier of the task

        Returns:
            tuple: tuple containing the data asoociated with the task
            (id, user_id, task_type, task_status, ip, exec_start, exec_finish)
        """
        pass

    @abstractmethod
    def update_task_status(self, user_id: str, task_id: str, status: str) -> None:
        """Updates the status of a task in the database.
        NOTICE: adds exec_finish timestamp to the task. Might be changed in the future.

        Args:
            user_id (str): identifier of the user who created the task
            task_id (str): identifier of the task
            status (str): new status of the task
        """
        pass

    @abstractmethod
    def create_user(self, email: str, roles: Optional[List[str]] = None) -> Tuple:
        """Creates a new user in the database. Returns the user data.

        Args:
            email (str): email address of the user
            roles (list[str], optional): list of roles for the user. Defaults to ['data'].

        Returns:
            tuple: tuple containing the user data (id, email, roles, active).
        """
        pass

    @abstractmethod
    def update_user(self, email: str, roles: List[str]) -> Tuple:
        """Creates a new user in the database. Returns the user data.

        Args:
            email (str): email address of the user
            roles (list[str], optional): list of roles for the user..

        Returns:
            tuple | None: tuple containing the user data (id, email, roles, active).
        """
        pass

    @abstractmethod
    def get_user(self, email: str) -> Optional[Tuple]:
        """Gets the user data from the database.

        Args:
            email (str): email address of the user

        Returns:
            tuple | None: tuple containing the user data (id, email, roles, active). None if does not exist.
        """
        pass

    @abstractmethod
    def get_user_by_id(self, id: str) -> Optional[Tuple]:
        """Gets the user data from the database.

        Args:
            id (str): id of the user

        Returns:
            tuple | None: tuple containing the user data (id, email, roles, active). None if does not exist.
        """
        pass

    @abstractmethod
    def get_role(self, email: str) -> Optional[Tuple]:
        """Gets the role of a user from the database.

        Args:
            email (str): email address of the user

        Returns:
            tuple | None: tuple containing the user role. None if does not exist.
        """
        pass


class AbstractDatabaseManager(ABC):
    @classmethod
    @abstractmethod
    def initialize(cls):
        """Initializes the database manager."""
        pass

    @classmethod
    @abstractmethod
    def setup_model(cls):
        """Sets up the database model. Runs once on startup to assure the database is set up correctly."""
        pass

    @classmethod
    @abstractmethod
    def release_connection(cls, connection):
        """Releases the connection back."""
        pass

    @classmethod
    @abstractmethod
    def get_connection(cls):
        """Gets a connection to the database."""
        pass
