from dotenv import load_dotenv
import os
import datetime
import pytz
import data_storage as ds
import logging

logging.basicConfig(level=logging.INFO)

load_dotenv() # load environment variables from .env file
db_host = os.getenv("DB_HOST")
db_user = os.getenv("DB_USER")
db_password = os.getenv("DB_PASSWORD")
db_name = os.getenv("DB_NAME")

database = ds.DBClient(str(db_host), str(db_name), str(db_user), str(db_password))

spot_array = [('us-east-1', 'us-east-1c', 'r5.24xlarge', 'Linux/UNIX', '3.162200', datetime.datetime.now(pytz.UTC), datetime.datetime.now(pytz.UTC))]

num_datos = database.insert_spot_array(spot_array)

print(num_datos)