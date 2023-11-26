import logging
import os

from dotenv import load_dotenv

from packages.api_tasks import api_tasks
import datetime

if not os.path.exists('logs'):
    os.makedirs('logs')

# congigure logging
logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(f"./logs/{os.path.splitext(os.path.basename(__file__))[0]}.log"),
        ]
    )
logger = logging.getLogger()

task_manager = api_tasks.get_task_manager()

service_start = datetime.datetime.utcnow()

load_dotenv()
