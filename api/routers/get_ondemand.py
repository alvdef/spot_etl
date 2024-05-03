from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query

from database import AsyncSpotStorage

from core.dependencies import data_role
from models.info import OnDemandPriceResponse
from core.exceptions import INTERNAL_SERVER_EXCEPTION, NOT_FOUND_DB_EXCEPTION


router = APIRouter(
    prefix="/ondemand",
    tags=["prices"],
    dependencies=[Depends(data_role)],
    responses={404: {"description": "Not found"}},
)


@router.get("/prices", response_model=List[OnDemandPriceResponse])
async def get_on_demand_prices(
    ids: List[int] = Query(None, description="List of IDs"),
    regions: List[str] = Query(None, description="List of regions"),
    instance_types: List[str] = Query(None, description="List of instance types"),
    product_descriptions: List[str] = Query(
        None, description="List of product descriptions"
    ),
    on_demand_prices: List[float] = Query(None, description="List of spot prices"),
) -> List[OnDemandPriceResponse]:
    try:
        storage = AsyncSpotStorage()
        prices = await storage.get_on_demand_prices(
            regions=regions,
            instance_types=instance_types,
            product_descriptions=product_descriptions,
            on_demand_prices=on_demand_prices,
        )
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
    except HTTPException as e:
        raise e
    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/regions", response_model=List[str])
async def get_regions() -> List[str]:
    try:
        storage = AsyncSpotStorage()
        od_regions = await storage.get_regions(spot=False)

        return od_regions

    except HTTPException as e:
        raise e
    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/info")
async def get_attributes():
    try:
        storage = AsyncSpotStorage()
        response = await storage.attributes_all_regions(spot=False)

        return response

    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/overview")
async def overview():
    try:
        storage = AsyncSpotStorage()
        res = await storage.overview(spot=False)
        return res

    except HTTPException as e:
        raise e
    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION
