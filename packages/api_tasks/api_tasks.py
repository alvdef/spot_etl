import concurrent.futures
from packages.empty_logger import empty_logger

def get_task_manager(logger=None) -> 'TaskManager':
    return TaskManager(logger)

class TaskManager:
    """
    A class used to manage tasks using a ProcessPoolExecutor.

    Args:
    - logger (empty_logger.EmptyLogger): A logger object to log messages. Defaults to empty_logger.EmptyLogger().

    Methods:
    - submit_task(user_id, task, *args): Submits a task to the executor.
    - cancel_task(user_id): Cancels a task.
    - get_status_one(user_id): Gets the status of a single task.
    - get_status_all(): Gets the status of all tasks.
    - shutdown(): Shuts down the executor.
    """

    def __init__(self, logger=empty_logger.EmptyLogger()):
        self.__tasks = {}
        self.__process_executor = concurrent.futures.ProcessPoolExecutor()
        self.log = logger
    
    def __del__(self):
        self.shutdown()


    def __get_task(self, user_id) -> concurrent.futures.Future:
        """
        Gets a task by user_id.

        Args:
        - user_id (Any): The user_id of the task.

        Returns:
        - concurrent.futures.Future: The task.
        """
        return self.__tasks.get(user_id)
    
           
    def __remove_task(self, user_id) -> None:
        """
        Removes a task by user_id.

        Args:
        -user_id (Any): The user_id of the task.
        """
        del self.__tasks[user_id]

    def task_status_summary(self) -> dict:
        """
        Returns a dictionary with counts of different task statuses.

        Returns:
        - dict: A dictionary containing counts of finished, running, failed, and cancelled tasks.
        """
        status_counts = {'finished': 0, 'running': 0, 'failed': 0, 'cancelled': 0}
        
        for task_id, task in self.__tasks.items():
            if task.done():
                if task.cancelled():
                    status_counts['cancelled'] += 1
                elif task.exception():
                    status_counts['failed'] += 1
                else:
                    status_counts['finished'] += 1
            else:
                status_counts['running'] += 1
        
        return status_counts
    
    
    def submit_task(self, task_id, user_id, task, *args):
        """
        Submits a task to the executor.

        Args:
        - user_id (Any): The user_id of the task.
        - task (Callable): The task to be executed.
        - *args: The arguments to be passed to the task.

        Raises:
        - RuntimeError: If the task is already running or finished.
        """
        # if self.__get_task(user_id) is not None:
        #     raise RuntimeError("Task already running or finished")
        # max tasks per user? 
        
        self.__tasks.update({(task_id, user_id): self.__process_executor.submit(task, *args)})
    
    
    def cancel_task(self, user_id) -> bool:
        """
        Cancels a task.

        Args:
        - user_id (Any): The user_id of the task.

        Returns:
        - bool: True if the task was cancelled, False otherwise.

        Raises:
        - KeyError: If no task is running.
        - RuntimeError: If there was an error cancelling the task.
        """
        task = self.__get_task(user_id)
        
        if task is None:
            raise KeyError("No task running")
        elif task.done():
            result = task.result()
            self.__remove_task(user_id)
            return result
        
        task.cancel()
        if not task.cancelled():
            raise RuntimeError("Error cancelling task")
        else: 
            del self.__tasks[user_id]
            return "Task cancelled"
        
        
    def get_status_one(self, user_id) -> str:
        """
        Gets the status of a single task.

        Args:
        - user_id (Any): The user_id of the task.

        Returns:
        - str: The status of the task.

        Raises:
        - KeyError: If no task is running.
        - RuntimeError: If there was an error getting the task status.
        """
        task = self.__get_task(user_id)
        
        if task is None:
            raise KeyError("No task running")
            
        if not task.done():
            return "Task running"
        elif task.done():
            self.__remove_task(user_id)        
            result = task.result()
        elif task.cancelled():
            self.__remove_task(user_id) 
            result = "Task cancelled"
        elif task.exception():
            self.__remove_task(user_id)
            raise RuntimeError("Exception in task")
        else:
            raise RuntimeError("Error getting task status")
        
        return result
        
    def get_status_all(self):
        """
        Gets the status of all tasks.

        Returns:
        - dict_keys: The user_ids of all tasks.
        """
        return self.__tasks.keys()
        
        
    def shutdown(self):
        """
        Shuts down the executor.
        """
        self.__process_executor.shutdown()
