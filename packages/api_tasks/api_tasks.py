import concurrent.futures
from packages.empty_logger import empty_logger

def get_task_manager(logger=None) -> 'TaskManager':
    return TaskManager(logger)

class TaskManager:
    def __init__(self, logger=empty_logger.EmptyLogger()):
        self.__tasks = {}
        self.__process_executor = concurrent.futures.ProcessPoolExecutor()
        self.log = logger
        
    def __del__(self):
        self.shutdown()


    def __get_task(self, user_id) -> concurrent.futures.Future:
        return self.__tasks.get(user_id)
    
           
    def __remove_task(self, user_id) -> None:
        del self.__tasks[user_id]
    
    
    def submit_task(self, user_id, task, *args):
        if self.__get_task(user_id) is not None:
            raise RuntimeError("Task already running or finished")
        
        self.__tasks.update({user_id: self.__process_executor.submit(task, *args)})
    
    
    def cancel_task(self, user_id) -> bool:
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
        task = self.__get_task(user_id)
        
        if task is None:
            raise KeyError("No task running")
            
        if not task.done():
            return "Task running"
        else:
            result = task.result()
            self.__remove_task(user_id)
            return result
        
        
    def get_status_all(self):
        return self.__tasks.keys()
        
        
    def shutdown(self):
        self.__process_executor.shutdown()
