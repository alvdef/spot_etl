from typing import List
from fastapi import APIRouter, Depends, HTTPException

from ..models import AvailabilityZoneResponse, PriceQuery, SpotPriceResponse
from ..dependencies import verify_token
from api import logger

from packages.data_storage import postgres


router = APIRouter(
    prefix="",
    tags=["prices"],
    dependencies=[Depends(verify_token)],
    responses={404: {"description": "Not found"}},
)


@router.get("/prices", response_model=List[SpotPriceResponse])
async def get_prices(query: PriceQuery) -> List:
    try:
        storage = postgres.PostgresClient(logger)
        prices = storage.get_spot_prices(**query.model_dump())

        response_data = [SpotPriceResponse(
            region=price[1],
            av_zone=price[2],
            instance_type=price[3],
            product_description=price[4],
            spot_price=price[5],
            price_timestamp=price[6],
            retrieval_timestamp=price[7]
        ) for price in prices]
        
        return response_data
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


