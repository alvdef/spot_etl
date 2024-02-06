import logging


def get_logger() -> logging.Logger:
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    return logger

class EmptyLogger(logging.Logger):
    """
    A logger class that does nothing. All log methods are no-op.
    """

    def __init__(self, name="root", level=logging.NOTSET):
        super().__init__(name, level)

    def _log(self, level, msg, args, **kwargs):
        # Override _log method to make it a no-op
        pass
