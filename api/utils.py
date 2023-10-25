from datetime import datetime
from fastapi import HTTPException


def handle_dates(start: str or None, end: str or None) -> 'tuple[datetime, datetime]':
    """
    Given a start and end, returns a tuple with the sanitized values.
    If start or end are not provided, they will default to False.
    If only start is provided, end will default to the current datetime.
    If only end is provided, an error will be raised.
    If start is greater than end, an error will be raised.
    """
    if not start and not end:
        start = False
        end = False
    elif start and not end:
        start = datetime.strptime(start, "%Y-%m-%d-%H")
        end = datetime.now()
    elif not start and end:
        raise HTTPException(status_code=400, detail="end provided without start")
    elif start and end:
        start = datetime.strptime(start, "%Y-%m-%d-%H")
        end = datetime.strptime(end, "%Y-%m-%d-%H")
        if start > end:
            raise HTTPException(status_code=400, detail="start greater than end")
        
    return start, end

def to_datetime(timestamp: str) -> datetime:
    """
    Given a timestamp in the format YYYY-MM-DD-HH, returns a datetime object.
    """
    return datetime.strptime(timestamp, "%Y-%m-%d-%H")