from fastapi import HTTPException, status


# Exceptions
CREDENTIALS_EXCEPTION = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail='Could not validate credentials',
    headers={'WWW-Authenticate': 'Bearer'},
)

NON_VALID_USER_EXCEPTION = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail='User is not valid. Either not registered or not active.',
    headers={'WWW-Authenticate': 'Bearer'},
)

DATABASE_EXCEPTION = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    detail='Database error',
    headers={'WWW-Authenticate': 'Bearer'},
)

EXPIRED_TOKEN_EXCEPTION = HTTPException(
    status_code=status.HTTP_403_FORBIDDEN,
    detail='Token has expired',
    headers={'WWW-Authenticate': 'Bearer'},
)