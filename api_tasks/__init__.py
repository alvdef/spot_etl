from .futures import TaskManager as TaskManager
from .aws_lambda import LambdaTaskManager as LambdaTaskManager

__all__ = ["TaskManager", "LambdaTaskManager"]
