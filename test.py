from datetime import datetime, timedelta
import logging
import os
from pandas import date_range

import pytz
from packages.data_collection import aws_data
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
    pg = postgres.PostgresClient(logger)

    pg.overview()    


if __name__ == "__main__":
    main()