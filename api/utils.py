from datetime import datetime
from fastapi import HTTPException


def handle_dates(start_time: datetime or None, end_time: datetime or None) -> 'tuple[datetime, datetime]':
    """
    Given a start_time and end_time, returns a tuple with the sanitized values.
    If start_time or end_time are not provided, they will default to False.
    If only start_time is provided, end_time will default to the current datetime.
    If only end_time is provided, an error will be raised.
    If start_time is greater than end_time, an error will be raised.
    """
    if not start_time and not end_time:
        start_time = False
        end_time = False
    if start_time and not end_time:
        end_time = datetime.now()
    if not start_time and end_time:
        raise HTTPException(status_code=400, detail="end_time provided without start_time")
    if start_time and end_time:
        if start_time > end_time:
            raise HTTPException(status_code=400, detail="start_time greater than end_time")
    
    return start_time, end_time
