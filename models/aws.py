from typing import Mapping, Union, List, Dict
from datetime import datetime


type CloudwatchKeyValue = Mapping[str, Union[float, int]]
type CloudwatchDimensions = Mapping[str, str]
type CloudwatchMetrics = List[
    Dict[str, Union[str, List[CloudwatchDimensions], datetime, float]]
]
