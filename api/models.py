from typing import Dict, List, Tuple

from pydantic import BaseModel
from datetime import datetime

class SpotPriceQuery(BaseModel):
    id: int | None = None
    region: str | None = None
    av_zone: str | None = None
    instance_type: str | None = None
    product_description: str | None = None
    spot_price: float | None = None
    price_timestamp: Tuple[datetime, datetime] | None = None
    retrieval_timestamp: Tuple[datetime, datetime] | None = None
    
    
class SpotPriceResponse(BaseModel):
    id: int
    region: str
    av_zone: str
    instance_type: str
    product_description: str
    spot_price: float
    price_timestamp: datetime
    retrieval_timestamp: datetime
    
class OnDemandPriceQuery(BaseModel):
    region: str | None = None
    instance_type: str | None = None
    product_description: str | None = None
    on_demand_price: float | None = None
    
class OnDemandPriceResponse(BaseModel):
    region: str
    instance_type: str
    product_description: str
    on_demand_price: float
    
class ZoneListResponse(BaseModel):
    on_demand: List[str]
    spot: Dict[str, List[str]]