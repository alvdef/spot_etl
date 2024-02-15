from typing import Dict, Any
import logging
import os

class ContextLoggerAdapter(logging.LoggerAdapter):
    extra: Dict[str, Any] = {}  # Add this line to declare the type of extra

    def process(self, msg, kwargs):
        process_id = self.extra.get("process_id")
        if process_id:
            return "[ID: %s] %s" % (process_id, msg), kwargs
        else:
            return msg, kwargs


def get_logger() -> logging.Logger:
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    return logger


def get_logger_nm(invoker_name: str, process_id: str = "") -> logging.Logger:
    # logger_name = get_file_basename(invoker_name)
    logger_name = invoker_name
    # Create a custom logger
    logger = logging.getLogger(logger_name)

    # Set the level of this logger
    logger.setLevel(logging.INFO)

    # Check if logger already has handlers to avoid duplicate logs
    if not logger.handlers:
        # Create handlers
        handler = logging.FileHandler(f"./logs/{logger_name}.log")
        handler.setLevel(logging.INFO)

        # Create formatters and add it to handlers
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        handler.setFormatter(formatter)

        # Add handlers to the logger
        logger.addHandler(handler)

    return ContextLoggerAdapter(logger, {"process_id": process_id})  # type: ignore

def get_file_basename(file_path: str) -> str:
    name = os.path.split(file_path)[1]
    # Eliminar el primer carácter (el punto) de la extensión
    ext = os.path.splitext(name)[1][1:]
    return ext

class EmptyLogger(logging.Logger):
    """
    A logger class that does nothing. All log methods are no-op.
    """

    def __init__(self, name="root", level=logging.NOTSET):
        super().__init__(name, level)

    def _log(self, level, msg, args, **kwargs):
        # Override _log method to make it a no-op
        pass
