import asyncio
from typing import Optional
import json
import requests

from database import AsyncpgDatabaseManager, AsyncSpotStorage
from models.index import InterruptionResponse, InterruptionDict

URL_INTERRUPTIONS = "https://spot-bid-advisor.s3.amazonaws.com/spot-advisor-data.json"


def process_data(data: InterruptionResponse) -> InterruptionDict:
    data_dict = {}
    for region, region_data in data.items():
        for product_description, product_data in region_data.items():
            for instance_type, instance_data in product_data.items():
                pd = "Linux/UNIX" if product_description == "Linux" else "Windows"
                key = (region, instance_type, pd)
                data_dict[key] = instance_data["r"]

    return data_dict


def get_ec2_spot_interruption() -> Optional[InterruptionResponse]:
    try:
        response = requests.get(url=URL_INTERRUPTIONS)
        spot_advisor = json.loads(response.text)["spot_advisor"]
    except requests.exceptions.ConnectionError:
        return

    return spot_advisor


async def main():
    data = get_ec2_spot_interruption()
    if not data:
        print("Failed to get spot advisor data")
        return False

    data_dict = process_data(data)

    await AsyncpgDatabaseManager.initialize()
    storage = AsyncSpotStorage()
    await storage.insert_eviction_risk(data_dict)


if __name__ == "__main__":
    if not asyncio.run(main()):
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
