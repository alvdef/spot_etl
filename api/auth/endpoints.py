import os

from fastapi import FastAPI, Request
from jwt import ExpiredSignatureError
from starlette.middleware.sessions import SessionMiddleware
from authlib.integrations.starlette_client import OAuthError

from packages.data_storage import postgres

from api import logger
from api.exceptions import DATABASE_EXCEPTION, NON_VALID_USER_EXCEPTION, CREDENTIALS_EXCEPTION
from api.models.auth import UserToken
from api.auth.jwt import create_token_response, decode_token, read_payload
from api.auth.config import oauth

auth_app = FastAPI()


# Set up auth middleware
SECRET_KEY = os.getenv('SECRET_KEY')
if SECRET_KEY is None:
    raise 'Missing SECRET_KEY'

auth_app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)


@auth_app.get('/login')
async def login(request: Request):
    redirect_uri = request.url_for('validate')  # This creates the url for the /auth endpoint
    return await oauth.google.authorize_redirect(request, redirect_uri)


@auth_app.get('/validate')
async def validate(request: Request, state: str):
    if not request.session.get('_state_google_' + state):
        request.session['_state_google_' + state] = {
            'data': {'redirect_uri': 'postmessage'}}
        
    try:
        token = await oauth.google.authorize_access_token(request)
    
    except OAuthError as e:
        print(e)
        raise CREDENTIALS_EXCEPTION
    
    if 'userinfo' not in token:
        payload = read_payload(token['id_token'])
        user_email = payload['email']
    else:
        user_email = token['userinfo']['email']
        
    try:
        storage = postgres.PostgresClient(logger=logger)
        user = storage.get_user(user_email)
        if user is None or user is False:
            raise NON_VALID_USER_EXCEPTION
        
    except Exception as e:
        print(e)
        raise DATABASE_EXCEPTION

    return create_token_response(user)

@auth_app.post('/refresh', response_model=UserToken)
async def refresh(request: Request):
    token = request.session.get('refresh_token')
    if token is None:
        raise CREDENTIALS_EXCEPTION
    
    try:
        payload = decode_token(token)
        
    except ExpiredSignatureError:
        # redirect /auth/login
        raise CREDENTIALS_EXCEPTION
        
    user_id = payload.get('sub')
    if user_id is None:
        raise CREDENTIALS_EXCEPTION
    
    try:
        storage = postgres.PostgresClient(logger=logger)
        user = storage.get_user_by_id(user_id)
        if user is None or user is False:
            raise NON_VALID_USER_EXCEPTION
        
    except Exception:
        raise DATABASE_EXCEPTION

    return create_token_response(user)
