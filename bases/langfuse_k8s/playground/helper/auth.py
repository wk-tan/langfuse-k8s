import uuid

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import APIRouter, Depends, Request, status
from langfuse_k8s.settings.core import PromptPlaygroundSettings
from starlette.config import Config
from starlette.responses import RedirectResponse

router = APIRouter()
settings = PromptPlaygroundSettings()  # pyright: ignore


starlette_config = Config(
    environ={
        "GOOGLE_CLIENT_ID": settings.GOOGLE_CLIENT_ID,
        "GOOGLE_CLIENT_SECRET": settings.GOOGLE_CLIENT_SECRET,
    }
)
oauth = OAuth(starlette_config)
oauth.register(
    name="google",
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)


def get_user(request: Request):
    user = request.session.get("user")
    if user:
        return user["name"]
    return None


@router.get("/health_check", status_code=status.HTTP_200_OK)
async def health_check():
    """Simple health check endpoint for Cloud Run."""
    return {"status": "ok"}


@router.get("/")
def public(user: dict = Depends(get_user)):
    if user:
        return RedirectResponse(url="/playground/?__theme=light")
    else:
        return RedirectResponse(url="/login")


@router.get("/logout")
async def logout(request: Request):
    request.session.pop("user", None)
    return RedirectResponse(url="/")


@router.get("/login")
async def login(request: Request):
    redirect_uri = request.url_for("auth")
    # If your app is running on https, you should ensure that the
    # `redirect_uri` is https, e.g. uncomment the following lines:
    # from urllib.parse import urlparse, urlunparse

    # redirect_uri = urlunparse(urlparse(str(redirect_uri))._replace(scheme="https"))
    return await oauth.google.authorize_redirect(request, redirect_uri)  # pyright: ignore


@router.get("/auth")
async def auth(request: Request):
    try:
        access_token = await oauth.google.authorize_access_token(request)  # pyright: ignore
    except OAuthError:
        return RedirectResponse(url="/")
    request.session["user"] = dict(access_token)["userinfo"]
    request.session["session_id"] = str(uuid.uuid4())

    return RedirectResponse(url="/")
