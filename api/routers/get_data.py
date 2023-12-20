from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Dict, Tuple, List, Optional

from packages.data_storage import postgres

from api import logger
from api.dependencies import data_role
from api.models.info import SpotPriceQuery, SpotPriceResponse, OnDemandPriceQuery, OnDemandPriceResponse, ZoneListResponse
from api.utils import format_data_for_graphing

router = APIRouter(
    prefix="",
    tags=["prices"],
    dependencies=[Depends(data_role)],
    responses={404: {"description": "Not found"}},
)

@router.get("/prices/spot", response_model=List[SpotPriceResponse] | Dict[str, List])
async def get_spot_prices(
    ids: List[int] = Query(None, description="List of IDs"),
    regions: List[str] = Query(None, description="List of regions"),
    av_zones: List[str] = Query(None, description="List of availability zones"),
    instance_types: List[str] = Query(None, description="List of instance types"),
    product_descriptions: List[str] = Query(None, description="List of product descriptions"),
    spot_prices: List[float] = Query(None, description="List of spot prices"),
    price_timestamp: Tuple[datetime, datetime] = Query(None, description="Price timestamp range"),
    retrieval_timestamp: Tuple[datetime, datetime] = Query(None, description="Retrieval timestamp range"),

    graph: bool = Query(False, description="Return data in a format suitable for graphing"),
    
    # limit: Optional[int] = Query(100, description="Cantidad de resultados por página"),
    # offset: int = Query(0, description="Número de resultados a saltar"),
) -> List[SpotPriceResponse]:
    try:
        storage = postgres.PostgresClient(logger)
        # prices = storage.get_spot_prices(limit=limit, offset=offset, **query.model_dump())
        prices = storage.get_spot_prices(ids=ids, regions=regions, av_zones=av_zones, 
                                         instance_types=instance_types, product_descriptions=product_descriptions, 
                                         spot_prices=spot_prices, price_timestamp=price_timestamp, 
                                         retrieval_timestamp=retrieval_timestamp)
        if not prices:
            raise HTTPException(status_code=400, detail='No prices found')

        if not graph:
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
        
        else:
            return format_data_for_graphing(prices)
    
    except Exception as e:
        logger.error(e)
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
        logger.error(e)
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
        logger.error(e)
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
        logger.error(e)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/overview")
async def overview():
    try:
        storage = postgres.PostgresClient(logger)
        res = storage.overview()
        return res

    except Exception as e:
        logger.error(e)
        raise HTTPException(status_code=500, detail=str(e))
