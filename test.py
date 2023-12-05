from datetime import datetime, timedelta
import logging
import os
from pandas import date_range

import pytz
from packages.data_storage import postgres



def get_logger() -> logging.Logger:
    # congigure logging
    logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
            handlers=[
                logging.FileHandler(f"./logs/{os.path.splitext(os.path.basename(__file__))[0]}.log"),
            ]
        )
    return logging.getLogger()


def main():
    logger = get_logger()
    pg = postgres.PostgresClient(logger=logger)

    pg.create_user('alvaro.defrancisco03@gmail.com', ['data', 'task'])
    
    print(pg.get_user('alvaro.defrancisco03@gmail.com'))
    

if __name__ == "__main__":
    main()