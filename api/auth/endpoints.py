import os
from fastapi import FastAPI, Request
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import RedirectResponse
from authlib.integrations.starlette_client import OAuthError

from .config import oauth

auth_app = FastAPI()

# Set up auth middleware
SECRET_KEY = os.getenv('SECRET_KEY')
if SECRET_KEY is None:
    raise 'Missing SECRET_KEY'

auth_app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)


@auth_app.route('/login')
async def login(request: Request):
    redirect_uri = request.url_for('auth')  # This creates the url for the /auth endpoint
    return await oauth.google.authorize_redirect(request, redirect_uri)


@auth_app.route('/validate_token')
async def auth(request: Request):
    try:
        access_token = await oauth.google.authorize_access_token(request)
    except OAuthError:
        return RedirectResponse(url='/')
    user_data = await oauth.google.parse_id_token(request, access_token)
    request.session['user'] = dict(user_data)
    return RedirectResponse(url='/')
