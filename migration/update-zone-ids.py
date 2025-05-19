from database import Psycopg2DatabaseManager, SyncSpotStorage
from aws import AWSInfoRetriever


QUERY = """
    UPDATE instance_locations
    SET av_zone = %s
    WHERE region = %s AND av_zone = %s;
"""


def main():
    aws = AWSInfoRetriever()
    regions = aws.regions
    av_zones = {}
    for region in regions:
        aws_region = AWSInfoRetriever(region)
        av_zones.update({aws_region.region: aws_region.get_availability_zones_ids()})

    updates = []
    for region, zones in av_zones.items():
        for zone_letter, zone_id in zones.items():
            letter = zone_letter[-1]
            id = zone_id[-1]
            updates.append((id, region, letter))

    # Psycopg2DatabaseManager.initialize(pool=False)
    pg = SyncSpotStorage()
    num_updated = pg._execute_many(QUERY, updates)
    print(f"NUM UPDATES: {len(updates)}, NUM PUSHED: {num_updated}")

    Psycopg2DatabaseManager.close()


main()
