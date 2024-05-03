class UnfulfillableCapacityError(Exception):
    def __init__(self, message):
        super().__init__(message)


class InvalidParameterValueError(Exception):
    def __init__(self, message):
        super().__init__(message)


class MaxQuotaError(Exception):
    def __init__(self, message):
        super().__init__(message)


class InsufficientInstanceCapacityError(Exception):
    def __init__(self, message):
        super().__init__(message)


class AwsInfoRetrievalError(Exception):
    def __init__(self, message):
        super().__init__(message)
