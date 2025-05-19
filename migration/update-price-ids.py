from database import Psycopg2DatabaseManager, SyncSpotStorage
import csv


QUERY = """
    UPDATE spot_prices
    SET id_instance = %s
    WHERE price_timestamp = %s AND id_instance = %s;
"""


def main():
    with open('updates.csv', mode='r') as file:
        reader = csv.reader(file)
    updates = [(row[0], row[1], row[2]) for row in reader]

    # Psycopg2DatabaseManager.initialize(pool=False)
    pg = SyncSpotStorage()
    num_updated = pg._execute_many(QUERY, updates)
    print(f"NUM UPDATES: {len(updates)}, NUM PUSHED: {num_updated}")

    Psycopg2DatabaseManager.close()


main()
