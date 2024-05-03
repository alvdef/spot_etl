from collections import defaultdict
from datetime import timezone, timedelta, datetime
from typing import List, Union
from dateutil.rrule import rrule, HOURLY


def handle_dates(
    start_time: Union[datetime, bool],
    end_time: Union[datetime, bool],
    timedelta_hours: int = 0,
):
    if isinstance(start_time, bool):
        start_time = datetime.now(tz=timezone.utc) - timedelta(
            hours=timedelta_hours + 1
        )

    if isinstance(end_time, bool):
        end_time = datetime.now(tz=timezone.utc) - timedelta(hours=timedelta_hours)

    if start_time and isinstance(start_time, datetime):
        start_time = start_time.replace(minute=0, second=0, microsecond=0)

    if end_time and isinstance(end_time, datetime):
        end_time = end_time.replace(minute=0, second=0, microsecond=0)

    return start_time, end_time


def group_data(data: List, group_keys: List, value_key: int) -> defaultdict:
    grouped_data = defaultdict(list)
    for entry in data:
        group = tuple(entry[key] for key in group_keys)
        value = entry[value_key]
        grouped_data[group].append(value)
    return grouped_data


def date_range(start: datetime, end: datetime) -> List[datetime]:
    return list(rrule(HOURLY, dtstart=start, until=end))
