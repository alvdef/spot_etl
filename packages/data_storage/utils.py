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