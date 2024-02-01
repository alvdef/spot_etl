import os
from typing import Dict, Tuple
import wget
import subprocess


def format_tuple(price: Dict) -> Tuple[str, str, str, str, float, str]:
    """
    Formats the response from describe_spot_price_history into a tuple.

    Parameters:
    - price (dict): A dictionary containing the spot price information.
    - region (str): A string representing the region name.
    - start_time (datetime): A datetime object representing the start time of the spot price history.

    Returns:
    - A tuple containing the formatted spot instance information.
    """
    return (
        price["AvailabilityZone"][:-1],
        price["AvailabilityZone"][-1],
        price["InstanceType"],
        price["ProductDescription"],
        float(price["SpotPrice"]),
        price["Timestamp"].strftime("%Y-%m-%d %H:%M:%S"),
    )


def download_file(url, temp_dir):
    path = wget.download(url, out=os.path.join(temp_dir, f"{url.split('/')[-2]}.csv"))
    subprocess.run(f"sed -i '1,5d' {path}", shell=True)
    return path
