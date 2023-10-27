import logging
import os

from packages.api_tasks import api_tasks

if not os.path.exists('logs'):
    os.makedirs('logs')

# congigure logging
# logging.basicConfig(
#         level=logging.INFO,
#         format="%(asctime)s [%(levelname)s] %(message)s",
#         handlers=[
#             logging.FileHandler(f"./logs/{os.path.splitext(os.path.basename(__file__))[0]}.log"),
#             logging.StreamHandler()
#         ]
#     )
# logger = logging.getLogger()

task_manager = api_tasks.get_task_manager()

