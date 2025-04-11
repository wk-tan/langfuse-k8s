from authlib.integrations.flask_client import OAuth
from flask import Flask, redirect, request, session, url_for
from utils.settings import Settings

# Flask server setup
server = Flask(__name__)
server.secret_key = "de_secret_key"

settings = Settings()

# Configure Google OAuth
oauth = OAuth(server)
google = oauth.register(
    name="google",
    client_id=settings.GOOGLE_CLIENT_ID,
    client_secret=settings.GOOGLE_CLIENT_SECRET,
    access_token_url="https://oauth2.googleapis.com/token",
    access_token_params=None,
    authorize_url="https://accounts.google.com/o/oauth2/auth",
    authorize_params=None,
    api_base_url="https://www.googleapis.com/oauth2/v2/",
    client_kwargs={
        "scope": "openid email profile",
    },
    userinfo_endpoint="https://www.googleapis.com/oauth2/v3/userinfo",
    jwks_uri="https://www.googleapis.com/oauth2/v3/certs",
)


@server.before_request
def check_login():
    # Allow unauthenticated access only to login/logout pages
    if session.get("user") is None and request.endpoint not in (
        "login",
        "authorize",
        "static",
    ):
        return redirect(url_for("login"))


@server.route("/")
def home():
    user = session.get("user")
    if user:
        return redirect("/dashboard")  # Redirect to dashboard
    return '<a href="/login">Login with Google</a>'


@server.route("/login")
def login():
    return google.authorize_redirect(url_for("authorize", _external=True))


@server.route("/authorize")
def authorize():
    token = google.authorize_access_token()
    user_info = google.get("userinfo").json()
    session["user"] = user_info  # Store user session
    return redirect("/dashboard")


@server.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("home"))
