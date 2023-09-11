
class EmptyLogger:
    """
    A logger class that does nothing. All log methods are no-op.
    """
    def __init__(self):
        pass
    
    def error(self, *args, **kwargs):
        pass
    
    def info(self, *args, **kwargs):
        pass
        
    def warning(self, *args, **kwargs):
        pass
    
    def debug(self, *args, **kwargs):
        pass
    
    def critical(self, *args, **kwargs):
        pass
    
    def exception(self, *args, **kwargs):
        pass

""" An object that does nothing. Prevents the need to check for None.
"""
empty_logger = EmptyLogger()