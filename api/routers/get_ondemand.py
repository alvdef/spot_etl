from fastapi import APIRouter, Depends
from typing import List
from api.exceptions import INTERNAL_SERVER_EXCEPTION, NOT_FOUND_DB_EXCEPTION

from packages.database.asyncr.spot_storage import AsyncSpot

from api import logger
from api.dependencies import data_role
from api.models.info import OnDemandPriceQuery, OnDemandPriceResponse

router = APIRouter(
    prefix="/ondemand",
    tags=["prices"],
    dependencies=[Depends(data_role)],
    responses={404: {"description": "Not found"}},
)


@router.get("/prices", response_model=List[OnDemandPriceResponse])
async def get_on_demand_prices(
    query: OnDemandPriceQuery,
) -> List[OnDemandPriceResponse]:
    try:
        storage = AsyncSpot(logger)
        prices = await storage.get_on_demand_prices(**query.model_dump())
        if not prices:
            raise NOT_FOUND_DB_EXCEPTION

        response_data = [
            OnDemandPriceResponse(
                region=price[0],
                instance_type=price[1],
                product_description=price[2],
                on_demand_price=price[3],
            )
            for price in prices
        ]

        return response_data

    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/regions", response_model=List[str])
async def get_regions() -> List[str]:
    try:
        storage = AsyncSpot(logger)
        od_regions = await storage.get_distinct_values(attribute="region", spot=False)

        return od_regions

    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/info")
async def get_attributes():
    try:
        storage = AsyncSpot(logger)
        response = await storage.attributes_all_regions(spot=False)

        return response

    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/overview")
async def overview():
    try:
        storage = AsyncSpot(logger)
        res = await storage.overview(spot=False)
        return res

    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION
