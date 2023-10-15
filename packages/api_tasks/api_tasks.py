import concurrent.futures
import asyncio  #TODO: probar task_manager con asyncio para ver logs

def get_task_manager(logger) -> 'TaskManager':
    return TaskManager(logger)

class TaskManager:
    def __init__(self, logger):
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
        
        self.__tasks.update({user_id: self.__process_executor.submit(task, *args, self.log.handlers[0].baseFilename)})
    
    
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
        
        
        
        
# executed in a process that performs logging
def logger_process(queue):
    # create a logger
    logger = logging.getLogger('app')
    # configure a stream handler
    logger.addHandler(logging.StreamHandler())
    # log all messages, debug and up
    logger.setLevel(logging.DEBUG)
    # report that the logger process is running
    logger.info(f'Logger process running.')
    # run forever
    while True:
        # consume a log message, block until one arrives
        message = queue.get()
        # check for shutdown
        if message is None:
            logger.info(f'Logger process shutting down.')
            break
        # log the message
        logger.handle(message)
