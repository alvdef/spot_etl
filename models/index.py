# region, product_description, instance_type, {s, r}
from datetime import datetime
from typing import Dict, Tuple
from enum import Enum


type InterruptionResponse = Dict[str, Dict[str, Dict[str, Dict[str, int]]]]
# (region, instance_type, product_description): r
type InterruptionDict = Dict[Tuple[str, str, str], int]

type InstanceLocation = Tuple[str, str, str, str]
type RawSpotPrice = Tuple[str, str, str, str, float, datetime]

type OnDemandPrice = Tuple[str, str, str, float]


class OrderCriteria(Enum):
    NO_ORDER = "NO_ORDER"
    TIMESTAMP_ASC = "TIMESTAMP_ASC"
    TIMESTAMP_DESC = "TIMESTAMP_DESC"
