"""
Login Page for Pulsifi Prompt Lab.
Handles Google OAuth authentication UI.
"""

from langfuse_k8s.playground.config.settings import APP_NAME
from langfuse_k8s.playground.core.auth.manager import auth_manager
from nicegui import app, ui


def create_login_page():
    """Create the login page UI."""
    with ui.column().classes("w-full max-w-md mx-auto mt-20 gap-6"):
        # Login card
        with ui.card().classes("w-full p-6"):
            ui.markdown(f"## **{APP_NAME}**").classes("text-blue-600 m-0 font-bold")
            ui.markdown("### 🔐 Sign In").classes("text-center mb-4 text-gray-700")

            # Google login button
            def initiate_google_login():
                # Generate the actual Google OAuth URL with dynamic base URL detection
                if ui.context.client.request:
                    scheme = (
                        "https"
                        if ui.context.client.request.url.scheme == "https"
                        else "http"
                    )
                    host = ui.context.client.request.url.netloc
                    base_url = f"{scheme}://{host}"
                else:
                    base_url = app.storage.general.get(
                        "base_url", "http://localhost:8081"
                    )
                redirect_uri = f"{base_url}/auth/callback"
                google_oauth_url = auth_manager.login_url(redirect_uri)

                # Redirect to Google OAuth
                ui.navigate.to(google_oauth_url, new_tab=True)
                ui.notify("Redirecting to Google sign-in...", type="info")

            ui.button(
                "🔐 Sign in with Google",
                on_click=initiate_google_login,
            ).classes(
                "w-full bg-blue-600 hover:bg-blue-700 text-white py-3 text-lg font-semibold rounded-lg shadow-md transition-colors"
            )

        # Info card
        with ui.card().classes("w-full p-4 bg-blue-50 border border-blue-200"):
            ui.markdown("**Welcome to Pulsifi Prompt Lab**").classes(
                "text-blue-800 mb-2"
            )
            ui.label(
                "Sign in with your Google account to access the prompt playground and manage your AI workflows."
            ).classes("text-blue-700 text-sm")

        # Footer
        ui.label("Powered by NiceGUI & Google OAuth").classes(
            "text-center text-gray-400 text-xs mt-4"
        )
