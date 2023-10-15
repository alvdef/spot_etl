from pydantic import BaseModel
from typing import Union, List
from datetime import datetime

class PriceQuery(BaseModel):
    region: Union[str, None] = None
    av_zone: Union[str, None] = None
    instance_type: Union[str, None] = None
    product_description: Union[str, None] = None
    spot_price: Union[float, None] = None
    price_timestamp: Union[datetime, None] = None
    retrieval_timestamp: Union[datetime, None] = None
    
class SpotPrice(BaseModel):
    region: str
    av_zone: str
    instance_type: str
    product_description: str
    spot_price: float
    price_timestamp: datetime
    retrieval_timestamp: datetime
    
class RetrievalAnalytics(BaseModel):
    region: str
    num_prices: int
    num_az: int
    num_it: int
    start_time: datetime
    end_time: datetime
    
class PriceStats(BaseModel):
    region: str
    instance_type: str
    product_description: str
    num_prices: int
    on_demand_spot: float
    min: float
    max: float
    mean: float
    median: float
    quartiles: List[float]
    deciles: List[float]
    start_time: datetime
    end_time: datetime