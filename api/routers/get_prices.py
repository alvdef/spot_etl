from typing import Dict, List, Union
from datetime import datetime
from fastapi import APIRouter, Depends, Query

from database import AsyncSpotStorage
from log import get_logger

from core.dependencies import data_role
from core.exceptions import INTERNAL_SERVER_EXCEPTION, NOT_FOUND_DB_EXCEPTION
from core.utils import format_data_for_graphing
from models.info import SpotPriceResponse

logger = get_logger()
router = APIRouter(
    prefix="/{spot}",
    tags=["prices"],
    dependencies=[Depends(data_role), Depends(check_spot)],
    responses={404: {"description": "Not found"}},
)


@router.get("/prices", response_model=Union[List[SpotPriceResponse], Dict[str, List]])
async def get_spot_prices(
    spot: 
    ids: List[int] = Query(None, description="List of IDs"),
    regions: List[str] = Query(None, description="List of regions"),
    av_zones: List[str] = Query(None, description="List of availability zones"),
    instance_types: List[str] = Query(None, description="List of instance types"),
    product_descriptions: List[str] = Query(
        None, description="List of product descriptions"
    ),
    spot_prices: List[float] = Query(None, description="List of spot prices"),
    price_start: datetime = Query(None, description="Price timestamp range"),
    price_end: datetime = Query(None, description="Price timestamp range"),
    retrieval_start: datetime = Query(None, description="Retrieval timestamp range"),
    retrieval_end: datetime = Query(None, description="Retrieval timestamp range"),
    graph: bool = Query(
        False, description="Return data in a format suitable for graphing"
    ),
    limit: int = Query(None, description="Limit the number of results"),
    offset: int = Query(None, description="Offset the results"),
) -> Union[List[SpotPriceResponse], Dict[str, List]]:
    price_timestamp = (price_start, price_end)
    retrieval_timestamp = (retrieval_start, retrieval_end)
    try:
        storage = AsyncSpotStorage(logger)
        prices = await storage.get_spot_prices(
            ids=ids,
            regions=regions,
            av_zones=av_zones,
            instance_types=instance_types,
            product_descriptions=product_descriptions,
            spot_prices=spot_prices,
            price_timestamp=price_timestamp,
            retrieval_timestamp=retrieval_timestamp,
            limit=limit,
            offset=offset,
        )
    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION

    if not prices:
        logger.error("No prices found")
        raise NOT_FOUND_DB_EXCEPTION

    if not graph:
        response_data = [
            SpotPriceResponse(
                id=price[0],
                region=price[1],
                av_zone=price[2],
                instance_type=price[3],
                product_description=price[4],
                spot_price=price[5],
                price_timestamp=price[6],
                retrieval_timestamp=price[7],
            )
            for price in prices
        ]

        return response_data

    else:
        return format_data_for_graphing(prices)


@router.get("/lastretrieval", response_model=SpotPriceResponse)
async def get_lastretrieval():
    try:
        storage = AsyncSpotStorage(logger)
        price = await storage.get_last_price()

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
            retrieval_timestamp=price[7],
        )
        return response_data

    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/availabilityzone", response_model=Dict[str, List[str]])
async def get_availabilityzone() -> Dict[str, List[str]]:
    try:
        storage = AsyncSpotStorage(logger)
        spot_azs = await storage.get_all_av_zones()

        return spot_azs

    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/info")
async def get_attributes(
    extended: bool = Query(
        False,
        description="Return extended attributes. Includes per region av. zones, instance types and product descriptions",
    )
):
    try:
        storage = AsyncSpotStorage(logger)
        if not extended:
            response = await storage.attributes_general(spot=True)
        else:
            response = await storage.attributes_all_regions(spot=True)

        return response

    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/overview")
async def overview():
    try:
        storage = AsyncSpotStorage(logger)
        res = await storage.overview(spot=True)
        return res

    except Exception as e:
        logger.error(e, exc_info=True)
        raise INTERNAL_SERVER_EXCEPTION
