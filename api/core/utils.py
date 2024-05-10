from typing import Dict, List, Optional, Tuple, Union
from datetime import datetime, timezone
import bcrypt
from fastapi import HTTPException
from collections import defaultdict

from core.exceptions import CREDENTIALS_EXCEPTION


def ceil(a: int, b: int) -> int:
    return -(-a // b)


def format_data_for_graphing(prices: List[Tuple]) -> Dict[str, List]:
    # Initialize the data structure
    data = {"datasets": []}

    # Group prices by label and timestamp
    price_groups = defaultdict(lambda: defaultdict(list))
    all_timestamps = []
    for price in prices:
        # rgion-instance_type-product_description
        # label = f"{price[1]}_{price[3]}_{price[4]}"
        label = (price[1], price[3], price[4])
        timestamp = price[7]
        price_value = price[5]
        price_groups[label][timestamp].append(price_value)
        all_timestamps.append(timestamp)

    # Create the datasets
    for label, timestamp_group in price_groups.items():
        dataset = {"label": label, "data": [], "max": 0, "min": 0, "avg": 0, "std": 0}
        for ts in sorted(set(all_timestamps)):
            if ts in timestamp_group:
                # Calculate the average price and count distinct prices
                pr = timestamp_group[ts]
                num_prices = len(pr)
                avg_price = sum(pr) / num_prices
                dataset["data"].append(avg_price)
            else:
                dataset["data"].append(None)
        data["datasets"].append(dataset)

    # Calculate the min, max, avg, and std for each dataset
    for dataset in data["datasets"]:
        # Exclude None values from calculations
        non_none_prices = [price for price in dataset["data"] if price is not None]
        if non_none_prices:
            dataset["max"] = max(non_none_prices)
            dataset["min"] = min(non_none_prices)
            dataset["avg"] = sum(non_none_prices) / len(non_none_prices)
        else:
            # Handle the case where all values are None
            dataset["max"] = None
            dataset["min"] = None
            dataset["avg"] = None

    # Create the labels (sorted unique timestamps)
    data["timestamps"] = sorted(
        set(ts.strftime("%d %b %H:%M") for ts in all_timestamps)
    )
    return data


def handle_dates(
    start: Optional[str], end: Optional[str]
) -> Tuple[Union[datetime, bool], Union[datetime, bool]]:
    """
    Given a start and end, returns a tuple with the sanitized values.
    If start or end are not provided, they will default to False.
    If only start is provided, end will default to the current datetime.
    If only end is provided, an error will be raised.
    If start is greater than end, an error will be raised.
    """
    start_ret = False
    end_ret = False

    if not start and not end:
        pass  # No changes needed for the default values
    elif start and not end:
        start_ret = datetime.strptime(start, "%Y-%m-%d-%H")
        end_ret = datetime.now(tz=timezone.utc)
    elif not start and end:
        raise HTTPException(status_code=400, detail="end provided without start")
    elif start and end:
        start_ret = datetime.strptime(start, "%Y-%m-%d-%H")
        end_ret = datetime.strptime(end, "%Y-%m-%d-%H")
        if start_ret > end_ret:
            raise HTTPException(status_code=400, detail="start greater than end")
        now = datetime.now(tz=timezone.utc)
        if start_ret > now or end_ret > now:
            raise HTTPException(
                status_code=400, detail="start or end is greater than current datetime"
            )

    return start_ret, end_ret


def compare_passwords(plain_password, hashed_password):
    if not bcrypt.checkpw(plain_password.encode(), hashed_password.encode()):
        print("Invalid password")
        raise CREDENTIALS_EXCEPTION
    return True


def encrypt_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt())
