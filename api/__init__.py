import datetime
import logging
import os

from dotenv import load_dotenv

from packages.api_tasks import api_tasks

# from packages.database.sync.database_manager import Psycopg2DatabaseManager as DatabaseManager

if not os.path.exists("logs"):
    os.makedirs("logs")

# congigure logging
logger = logging.getLogger("api")
logger.setLevel(logging.INFO)
handler = logging.FileHandler(f"./logs/api.log")
handler.setLevel(logging.INFO)

# Create formatters and add it to handlers
formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
handler.setFormatter(formatter)

# Add handlers to the logger
logger.addHandler(handler)


task_manager = api_tasks.get_task_manager()

service_start = datetime.datetime.utcnow()

load_dotenv()
