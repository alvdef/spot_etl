from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from api import logger
from api.dependencies import data_role
from api.models.info import SpotPriceQuery, SpotPriceResponse, OnDemandPriceQuery, OnDemandPriceResponse, ZoneListResponse

from packages.data_storage import postgres

router = APIRouter(
    prefix="",
    tags=["prices"],
    dependencies=[Depends(data_role)],
    responses={404: {"description": "Not found"}},
)

@router.get("/prices/spot", response_model=List[SpotPriceResponse])
async def get_spot_prices(
    query: SpotPriceQuery = Depends(SpotPriceQuery),
    
    limit: Optional[int] = Query(100, description="Cantidad de resultados por página"),
    offset: int = Query(0, description="Número de resultados a saltar"),
) -> List[SpotPriceResponse]:
    try:
        storage = postgres.PostgresClient(logger)
        prices = storage.get_spot_prices(limit=limit, offset=offset, **query.model_dump())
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
async def get_on_demand_prices(
    query: OnDemandPriceQuery,

    limit: Optional[int] = Query(100, description="Cantidad de resultados por página"),
    offset: int = Query(0, description="Número de resultados a saltar"),
    ) -> List[OnDemandPriceResponse]:
    try:
        storage = postgres.PostgresClient(logger)
        prices = storage.get_on_demand_prices(limit=limit, offset=offset, **query.model_dump())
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
