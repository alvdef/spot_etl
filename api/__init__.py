import datetime
from re import L
from dotenv import load_dotenv

from packages.api_tasks import LambdaTaskManager
from packages.utils import get_logger

logger = get_logger()

task_manager = LambdaTaskManager(logger)

service_start = datetime.datetime.utcnow()

load_dotenv()
