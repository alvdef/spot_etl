import json
import os
from typing import Optional
from logging import Logger
import boto3

from log import EmptyLogger


def get_task_manager(logger: Optional[Logger] = None) -> "LambdaTaskManager":
    return LambdaTaskManager() if logger is None else LambdaTaskManager(logger)


def get_function(task: str) -> str:
    if task == "retrieval":
        arn = str(os.getenv("RETRIEVAL_LAMBDA_FUNC_ARN"))
    # elif task == "control":
    #     arn = os.getenv("CONTROL_LAMBDA_FUNC_ARN")
    # elif task == "analytics":
    #     arn = os.getenv("ANALYTICS_LAMBDA_FUNC_ARN")
    else:
        raise ValueError("Invalid task")

    if isinstance(arn, str) and arn is not None:
        return arn
    else:
        raise ValueError("Invalid ARN")


class LambdaTaskManager:
    def __init__(self, logger: Logger = EmptyLogger()):
        self.log = logger
        self.lambda_client = boto3.client("lambda")

    def submit_task(self, task: str, *args) -> str:
        payload = {str(i): arg for i, arg in enumerate(args)}
        lambda_function_name = get_function(task)
        try:
            response = self.lambda_client.invoke(
                FunctionName=lambda_function_name,
                InvocationType="Event",  # Asynchronous execution
                Payload=json.dumps(payload),
            )
            request_id = response["ResponseMetadata"]["RequestId"]
            self.log.info(f"Task submitted - {response['ResponseMetadata']}")
            return request_id

        except Exception as e:
            self.log.error(f"Error submitting task: {e}")
            raise
