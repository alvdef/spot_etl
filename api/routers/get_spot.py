from datetime import datetime
from fastapi import APIRouter, Depends, Query
from typing import Dict, Tuple, List

from packages.data_storage import postgres

from api import logger
from api.dependencies import data_role
from api.exceptions import INTERNAL_SERVER_EXCEPTION, NOT_FOUND_DB_EXCEPTION
from api.models.info import SpotPriceResponse
from api.utils import format_data_for_graphing

router = APIRouter(
    prefix="/spot",
    tags=["prices"],
    dependencies=[Depends(data_role)],
    responses={404: {"description": "Not found"}},
)

@router.get("/prices", response_model=List[SpotPriceResponse] | Dict[str, List])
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
) -> List[SpotPriceResponse]:
    
    try:
        storage = postgres.PostgresClient(logger)
        prices = storage.get_spot_prices(ids=ids, regions=regions, av_zones=av_zones, 
                                         instance_types=instance_types, product_descriptions=product_descriptions, 
                                         spot_prices=spot_prices, price_timestamp=price_timestamp, 
                                         retrieval_timestamp=retrieval_timestamp)
        if not prices:
            raise NOT_FOUND_DB_EXCEPTION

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
        raise INTERNAL_SERVER_EXCEPTION
    

@router.get("/lastretrieval", response_model=SpotPriceResponse)
async def get_lastretrieval() -> SpotPriceResponse:
    try:
        storage = postgres.PostgresClient(logger)
        price = storage.get_last_price()
        if not price:
            raise NOT_FOUND_DB_EXCEPTION
        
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
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/availabilityzone", response_model=Dict[str, List[str]])
async def get_availabilityzone() -> Dict[str, List[str]]:
    try:
        storage = postgres.PostgresClient(logger)
        spot_azs = storage.get_av_zones()

        return spot_azs

    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION
    

@router.get("/info")
async def get_attributes():
    try:
        storage = postgres.PostgresClient(logger)
        response = storage.attributes_regions(spot=True)

        return response

    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/overview")
async def overview():
    try:
        storage = postgres.PostgresClient(logger)
        res = storage.overview(spot=True)
        return res

    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION
