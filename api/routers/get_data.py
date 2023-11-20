from collections import defaultdict
from typing import List
from fastapi import APIRouter, Depends, HTTPException

from ..models import SpotPriceQuery, SpotPriceResponse, OnDemandPriceQuery, OnDemandPriceResponse, ZoneListResponse
from ..dependencies import verify_token
from api import logger

from packages.data_storage import postgres


router = APIRouter(
    prefix="",
    tags=["prices"],
    dependencies=[Depends(verify_token)],
    responses={404: {"description": "Not found"}},
)


@router.get("/prices/spot", response_model=List[SpotPriceResponse])
async def get_spot_prices(query: SpotPriceQuery) -> List[SpotPriceResponse]:
    try:
        storage = postgres.PostgresClient(logger)
        prices = storage.get_spot_prices(**query.model_dump())
        if not prices:
            raise HTTPException(status_code=400, detail='No prices found')

        response_data = [SpotPriceResponse(
            id=price[0],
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


@router.get("/prices/ondemand", response_model=List[OnDemandPriceResponse])
async def get_on_demand_prices(query: OnDemandPriceQuery) -> List[OnDemandPriceResponse]:
    try:
        storage = postgres.PostgresClient(logger)
        prices = storage.get_on_demand_prices(**query.model_dump())
        if not prices:
            raise HTTPException(status_code=400, detail='No prices found')

        response_data = [OnDemandPriceResponse(
            region=price[0],
            instance_type=price[1],
            product_description=price[2],
            on_demand_price=price[3],
        ) for price in prices]
        
        return response_data
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/availabilityzone", response_model=ZoneListResponse)
async def get_availabilityzone() -> ZoneListResponse:
    try:
        storage = postgres.PostgresClient(logger)
        od_regions = storage.get_regions(spot=False)
        spot_azs = storage.get_av_zones()

        return {
            "on_demand": od_regions,
            "spot": spot_azs
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/lastretrieval", response_model=SpotPriceResponse)
async def get_lastretrieval() -> SpotPriceResponse:
    try:
        storage = postgres.PostgresClient(logger)
        price = storage.get_last_price()
        if not price:
            raise HTTPException(status_code=400, detail='No price found')
        response_data = SpotPriceResponse(
            id=price[0],
            region=price[1],
            av_zone=price[2],
            instance_type=price[3],
            product_description=price[4],
            spot_price=price[5],
            price_timestamp=price[6],
            retrieval_timestamp=price[7]
        )
        return response_data

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/overview")
async def overview():
    try:
        storage = postgres.PostgresClient(logger)
        res = storage.overview()
        return res

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
