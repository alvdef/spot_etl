from pydantic import BaseModel
from datetime import datetime

class PriceQuery(BaseModel):
    region: str | None = None
    av_zone: str | None = None
    instance_type: str | None = None
    product_description: str | None = None
    spot_price: float | None = None
    price_timestamp: str | None = None
    retrieval_timestamp: str | None = None
    
class SpotPriceResponse(BaseModel):
    region: str
    av_zone: str
    instance_type: str
    product_description: str
    spot_price: float
    price_timestamp: datetime
    retrieval_timestamp: datetime
