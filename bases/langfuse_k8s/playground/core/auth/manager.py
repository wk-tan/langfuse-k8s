"""
NiceGUI Authentication Manager
Provides OAuth Google authentication with session management for NiceGUI.
"""

import uuid
from typing import Optional
from urllib.parse import urlencode

from langfuse_k8s.playground.config.settings import app_settings
from nicegui import app, ui


class AuthManager:
    """Manages authentication state and OAuth flow for NiceGUI."""

    def __init__(self):
        """Initialize the authentication manager."""
        self.google_client_id = app_settings.GOOGLE_CLIENT_ID
        self.google_client_secret = app_settings.GOOGLE_CLIENT_SECRET
        self.secret_key = app_settings.SECRET_KEY

        # OAuth endpoints
        self.google_auth_url = "https://accounts.google.com/o/oauth2/v2/auth"
        self.google_token_url = "https://oauth2.googleapis.com/token"
        self.google_userinfo_url = "https://www.googleapis.com/oauth2/v2/userinfo"

    def is_authenticated(self) -> bool:
        """Check if the current user is authenticated."""
        return app.storage.user.get("authenticated", False)

    def get_current_user(self) -> Optional[dict]:
        """Get current user information from session."""
        if self.is_authenticated():
            return app.storage.user.get("user_info")
        return None

    def get_user_name(self) -> Optional[str]:
        """Get current user's name."""
        user = self.get_current_user()
        return user.get("name") if user else None

    def get_user_email(self) -> Optional[str]:
        """Get current user's email."""
        user = self.get_current_user()
        return user.get("email") if user else None

    def get_user_picture(self) -> Optional[str]:
        """Get current user's profile picture URL."""
        user = self.get_current_user()
        return user.get("picture") if user else None

    def login_url(self, redirect_uri: str) -> str:
        """Generate Google OAuth login URL."""
        params = {
            "client_id": self.google_client_id,
            "redirect_uri": redirect_uri,
            "scope": "openid email profile",
            "response_type": "code",
            "access_type": "offline",
            "prompt": "consent",
            "state": str(uuid.uuid4()),  # CSRF protection
        }
        return f"{self.google_auth_url}?{urlencode(params)}"

    def login(self, user_info: dict):
        """Log in a user with their information."""
        app.storage.user["authenticated"] = True
        app.storage.user["user_info"] = user_info
        app.storage.user["session_id"] = str(uuid.uuid4())

    def get_session_id(self) -> Optional[str]:
        """Get current session ID."""
        return app.storage.user.get("session_id") if self.is_authenticated() else None

    def logout(self):
        """Log out the current user."""
        app.storage.user.clear()

    def require_auth(self):
        """Decorator/middleware to require authentication for pages."""
        if not self.is_authenticated():
            # Redirect to login page
            ui.navigate.to("/login")
            return False
        return True

    def get_session_info_for_langfuse(self) -> dict:
        """Get session info formatted for Langfuse tracing."""
        try:
            if self.is_authenticated():
                return {
                    "user_email": self.get_user_email() or "unknown@domain.com",
                    "session_id": self.get_session_id() or str(uuid.uuid4()),
                }
        except (RuntimeError, AttributeError):
            # Handle case when called outside of NiceGUI page context
            pass

        # For testing purposes when not authenticated or outside page context
        return {
            "user_email": "test@pulsifi.me",  # Temporary hardcoded for testing
            "session_id": str(uuid.uuid4()),
        }


# Global auth manager instance
auth_manager = AuthManager()



def create_auth_component():
    """Create authentication component for navigation."""
    if not auth_manager.is_authenticated():
        return ui.button(
            "🔐 Login",
            on_click=lambda: ui.navigate.to("/login"),
        ).classes(
            "bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg font-medium transition-colors"
        )
    else:
        user = auth_manager.get_current_user()
        user_name = user.get("name", "User") if user else "User"
        user_picture = user.get("picture") if user else None

        with ui.row().classes("items-center gap-2"):
            # User avatar or icon
            if user_picture:
                ui.image(user_picture).classes("w-8 h-8 rounded-full")
            else:
                ui.icon("account_circle").classes("text-2xl text-white")

            # User name
            ui.label(f"Hi, {user_name}").classes("text-white font-medium")

            # Logout button
            def handle_logout():
                auth_manager.logout()
                ui.notify("Successfully logged out!", type="positive")
                ui.navigate.to("/login")

            ui.button(
                "Logout",
                on_click=handle_logout,
            ).props("flat").classes(
                "text-white hover:bg-slate-600 px-3 py-1 rounded transition-colors"
            )


# For development/testing - simple auth bypass
def dev_login_as_demo_user():
    """Development helper to login as demo user."""
    demo_user_info = {
        "email": "dev@pulsifi.me",
        "name": "Dev User",
        "picture": None,
    }
    auth_manager.login(demo_user_info)
