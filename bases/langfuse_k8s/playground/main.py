"""
Main entry point for Pulsifi Prompt Lab.
A comprehensive AI development platform with prompt playground, cache management, and authentication.
"""
# ruff: noqa: E402

import logging


class _NiceguiRequestNotSetFilter(logging.Filter):
    # Silences a known NiceGUI 3.x bug where prune_user_storage() hits a
    # request-less Client and raises RuntimeError('Request is not set').
    # The error is caught internally and harmless, but logged every ~10s.
    def filter(self, record: logging.LogRecord) -> bool:
        exc = record.exc_info
        if (
            exc
            and isinstance(exc[1], RuntimeError)
            and str(exc[1]) == "Request is not set"
        ):
            return False
        return True


logging.getLogger("nicegui").addFilter(_NiceguiRequestNotSetFilter())

# Import configuration
from langfuse_k8s.playground.config.settings import APP_NAME, app_settings

# Import core services
from langfuse_k8s.playground.core.auth.manager import (
    auth_manager,
)

# Import UI components
from langfuse_k8s.playground.ui.components.header_project_selector import (
    create_header_project_selector,
)

# Import UI pages
from langfuse_k8s.playground.ui.pages.cache_manager import create_cache_page
from langfuse_k8s.playground.ui.pages.dataset_generator import (
    create_dataset_generator_page,
)
from langfuse_k8s.playground.ui.pages.login import create_login_page
from langfuse_k8s.playground.ui.pages.playground import create_playground_ui
from nicegui import app, ui


def create_navigation():
    """Create modern navigation with collapsible sidebar and clean header."""
    hamburger_btn = None
    sidebar = None

    # Get current path for highlighting
    current_path = (
        ui.context.client.request.url.path if ui.context.client.request else "/"
    )

    # Header - only title and user info
    with ui.header().classes(
        "bg-gradient-to-r from-slate-800 to-slate-700 text-white shadow-lg"
    ):
        with ui.row().classes("w-full justify-between items-center px-6 py-3"):
            # Left side - hamburger menu + title
            with ui.row().classes("items-center gap-4"):
                # Hamburger menu button (only show if authenticated)
                if auth_manager.is_authenticated():
                    hamburger_btn = (
                        ui.button(icon="menu")
                        .props("flat round")
                        .classes(
                            "text-white hover:bg-slate-600 transition-colors hamburger-btn"
                        )
                    )

                # Brand/Logo section
                with ui.row().classes("items-center gap-3"):
                    ui.markdown(f"### 🚀 **{APP_NAME}**").classes(
                        "m-0 text-white font-bold"
                    )
                    ui.label(f"v{app_settings.VERSION}").classes(
                        "text-xs bg-blue-500 text-white px-2 py-1 rounded-full font-semibold"
                    )

            # Right side - project selector (only show if authenticated and on relevant pages)
            if auth_manager.is_authenticated():
                # Only show project selector on pages that use Langfuse projects
                # Hidden on: /cache (uses GCP), /login, /health_check, /auth/callback
                pages_with_project_selector = ["/playground", "/dataset-generator", "/"]
                if current_path in pages_with_project_selector:
                    header_project_selector = create_header_project_selector()
                    header_project_selector.build_ui()

    # Sidebar - collapsible navigation (only show if authenticated)
    if auth_manager.is_authenticated():
        with ui.left_drawer(elevated=True, bordered=True) as sidebar:
            sidebar.classes("bg-white shadow-xl")
            sidebar.style("width: 280px; border-right: 1px solid #e2e8f0;")

            # Sidebar header
            with ui.row().classes("w-full p-4 bg-slate-50 border-b"):
                ui.markdown("**Navigation**").classes(
                    "text-slate-700 font-semibold text-lg m-0"
                )

            # Navigation items - Grouped by functionality
            with ui.column().classes("w-full p-2 gap-3"):
                # Pulsifi Langfuse Group
                ui.markdown("**🚀 Pulsifi Langfuse**").classes(
                    "text-xs font-bold text-slate-600 uppercase tracking-wide px-2 mb-1"
                )

                # Playground
                playground_active = current_path == "/playground"
                with (
                    ui.row()
                    .classes(
                        "sidebar-nav-item w-full px-3 py-2 rounded-lg cursor-pointer transition-colors group "
                        + (
                            "bg-blue-100 border-l-4 border-blue-500"
                            if playground_active
                            else "hover:bg-blue-50"
                        )
                    )
                    .on("click", lambda: ui.navigate.to("/playground"))
                ):
                    playground_icon = ui.icon("sports_esports").classes(
                        "text-lg transition-transform cursor-help "
                        + ("text-blue-700" if playground_active else "text-blue-600")
                    )
                    with playground_icon:
                        ui.tooltip("Test & iterate prompts").classes("text-sm")

                    ui.markdown("**Playground**").classes(
                        "ml-3 m-0 transition-all "
                        + (
                            "text-blue-800 font-bold"
                            if playground_active
                            else "text-slate-700 group-hover:text-blue-700"
                        )
                    )

                # Dataset Generator
                dataset_generator_active = current_path == "/dataset-generator"
                with (
                    ui.row()
                    .classes(
                        "sidebar-nav-item w-full px-3 py-2 rounded-lg cursor-pointer transition-colors group "
                        + (
                            "bg-green-100 border-l-4 border-green-500"
                            if dataset_generator_active
                            else "hover:bg-green-50"
                        )
                    )
                    .on("click", lambda: ui.navigate.to("/dataset-generator"))
                ):
                    dataset_icon = ui.icon("science").classes(
                        "text-lg transition-transform cursor-help "
                        + (
                            "text-green-700"
                            if dataset_generator_active
                            else "text-green-600"
                        )
                    )
                    with dataset_icon:
                        ui.tooltip(
                            "Generate new datasets by collecting outputs from existing prompts. Select your source prompts, choose a target dataset, validate completeness, and create structured datasets for future use."
                        ).classes("max-w-sm text-sm")

                    ui.markdown("**Dataset Generator**").classes(
                        "ml-3 m-0 transition-all "
                        + (
                            "text-green-800 font-bold"
                            if dataset_generator_active
                            else "text-slate-700 group-hover:text-green-700"
                        )
                    )

                # Spacer
                ui.separator().classes("my-2 border-slate-200")

                # Pulsifi GCP Group
                ui.markdown("**☁️ Pulsifi GCP**").classes(
                    "text-xs font-bold text-slate-600 uppercase tracking-wide px-2 mb-1"
                )

                # Cache Manager
                cache_active = current_path == "/cache"
                with (
                    ui.row()
                    .classes(
                        "sidebar-nav-item w-full px-3 py-2 rounded-lg cursor-pointer transition-colors group "
                        + (
                            "bg-purple-100 border-l-4 border-purple-500"
                            if cache_active
                            else "hover:bg-purple-50"
                        )
                    )
                    .on("click", lambda: ui.navigate.to("/cache"))
                ):
                    cache_icon = ui.icon("storage").classes(
                        "text-lg transition-transform cursor-help "
                        + ("text-purple-700" if cache_active else "text-purple-600")
                    )
                    with cache_icon:
                        ui.tooltip("Manage document caches").classes("text-sm")

                    ui.markdown("**Cache Manager**").classes(
                        "ml-3 m-0 transition-all "
                        + (
                            "text-purple-800 font-bold"
                            if cache_active
                            else "text-slate-700 group-hover:text-purple-700"
                        )
                    )

                ui.separator().classes("my-4")

            # Sidebar footer - User info
            with ui.column().classes("w-full p-4 border-t mt-auto gap-3"):
                # User info section
                user = auth_manager.get_current_user()
                user_name = user.get("name", "User") if user else "User"
                user_picture = user.get("picture") if user else None

                # User avatar and name
                with ui.row().classes("items-center gap-2"):
                    if user_picture:
                        ui.image(user_picture).classes("w-8 h-8 rounded-full")
                    else:
                        ui.icon("account_circle").classes("text-2xl text-slate-500")

                    with ui.column().classes("flex-1"):
                        ui.label(user_name).classes(
                            "text-sm font-medium text-slate-700"
                        )
                        ui.label(user.get("email", "") if user else "").classes(
                            "text-xs text-slate-500"
                        )

                # Logout button
                def handle_logout():
                    auth_manager.logout()
                    ui.notify("Successfully logged out!", type="positive")
                    ui.navigate.to("/login")

                ui.button(
                    "🚪 Logout",
                    on_click=handle_logout,
                ).classes(
                    "w-full bg-red-50 hover:bg-red-100 text-red-700 border border-red-200 py-2 rounded transition-colors text-sm"
                )

        # Toggle sidebar function
        def toggle_sidebar():
            try:
                if sidebar.value:
                    sidebar.hide()
                else:
                    sidebar.show()
            except Exception as e:
                print(f"Sidebar toggle error: {e}")

        # Connect hamburger button to toggle
        if hamburger_btn is not None:
            hamburger_btn.on("click", toggle_sidebar)

        # Start with sidebar open
        try:
            sidebar.show()
        except Exception as e:
            print(f"Sidebar show error: {e}")

    return hamburger_btn, sidebar


@ui.page("/")
def index_page():
    """Redirect based on authentication status."""
    if auth_manager.is_authenticated():
        ui.navigate.to("/playground")
    else:
        ui.navigate.to("/login")


@ui.page("/playground")
def playground_page():
    """Playground page for prompt testing."""
    # Require authentication
    if not auth_manager.require_auth():
        return

    create_navigation()

    with ui.column().classes("w-full"):
        # Create playground UI
        create_playground_ui()


@ui.page("/cache")
def cache_page():
    """Cache management page."""
    # Require authentication
    if not auth_manager.require_auth():
        return

    create_navigation()

    with ui.column().classes("w-full p-4"):
        # Create cache page UI
        cache_page_instance = create_cache_page()
        # Load initial data when page is accessed
        cache_page_instance.on_mount()


@ui.page("/dataset-generator")
def dataset_generator_page():
    """Dataset generator page."""
    # Require authentication
    if not auth_manager.require_auth():
        return

    create_navigation()

    with ui.column().classes("w-full"):
        # Create dataset generator UI
        create_dataset_generator_page()


@ui.page("/login")
def login_page():
    """Login page."""
    # If already authenticated, redirect to playground
    if auth_manager.is_authenticated():
        ui.navigate.to("/playground")
        return

    create_navigation()

    with ui.column().classes("w-full"):
        create_login_page()


@ui.page("/health_check")
def health_check():
    """Health check endpoint for Cloud Run."""
    from starlette.responses import JSONResponse

    # Return a simple JSON response indicating the service is healthy
    return JSONResponse(
        content={
            "status": "healthy",
            "service": "Pulsifi Prompt Lab",
            "timestamp": str(ui.context.client.request.headers.get("date"))
            if ui.context.client.request
            else None,
        },
        status_code=200,
    )


@ui.page("/auth/callback")
def auth_callback():
    """Handle OAuth callback from Google."""
    from urllib.parse import parse_qs, urlparse

    import requests

    # Get authorization code from URL parameters
    request_url = ui.context.client.request.url if ui.context.client.request else None
    if not request_url:
        ui.notify("Authentication failed: No request URL", type="negative")
        ui.navigate.to("/login")
        return
    query_params = parse_qs(urlparse(str(request_url)).query)
    auth_code = query_params.get("code", [None])[0]

    if not auth_code:
        ui.notify(
            "Authentication failed: No authorization code received", type="negative"
        )
        ui.navigate.to("/login")
        return

    try:
        # Exchange authorization code for access token
        # Dynamically determine the base URL from the current request
        if ui.context.client.request:
            scheme = (
                "https" if ui.context.client.request.url.scheme == "https" else "http"
            )
            host = ui.context.client.request.url.netloc
            base_url = f"{scheme}://{host}"
        else:
            base_url = app.storage.general.get("base_url", "http://localhost:8081")
        redirect_uri = f"{base_url}/auth/callback"

        token_data = {
            "client_id": auth_manager.google_client_id,
            "client_secret": auth_manager.google_client_secret,
            "code": auth_code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        }

        token_response = requests.post(auth_manager.google_token_url, data=token_data)
        token_response.raise_for_status()
        token_info = token_response.json()

        # Get user information
        headers = {"Authorization": f"Bearer {token_info['access_token']}"}
        user_response = requests.get(auth_manager.google_userinfo_url, headers=headers)
        user_response.raise_for_status()
        user_info = user_response.json()

        # Login the user
        auth_manager.login(user_info)

        ui.notify(f"Welcome, {user_info.get('name', 'User')}!", type="positive")
        ui.navigate.to("/playground")

    except Exception as e:
        ui.notify(f"Authentication failed: {str(e)}", type="negative")
        ui.navigate.to("/login")


@app.on_startup
def _add_global_styles() -> None:
    ui.add_head_html("""
    <style>
    /* Enhanced header styling */
    .q-header {
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15) !important;
        backdrop-filter: blur(10px) !important;
        z-index: 2000 !important;
    }

    /* Sidebar styling */
    .q-drawer {
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
        box-shadow: 2px 0 8px rgba(0, 0, 0, 0.1) !important;
    }

    /* Sidebar navigation items */
    .sidebar-nav-item {
        transition: all 0.2s ease !important;
        border-radius: 8px !important;
        cursor: pointer !important;
    }

    .sidebar-nav-item:hover {
        transform: translateX(4px) !important;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1) !important;
    }

    /* Page content with proper spacing */
    .nicegui-content {
        padding-top: 80px !important; /* Account for header */
        transition: margin-left 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
    }

    /* Responsive design */
    @media (max-width: 768px) {
        .q-drawer {
            position: fixed !important;
            z-index: 3000 !important;
        }
    }

    /* Hamburger button animation */
    .hamburger-btn {
        transition: transform 0.2s ease !important;
    }

    .hamburger-btn:hover {
        transform: scale(1.1) !important;
    }

    /* Smooth icon transitions */
    .sidebar-nav-item:hover .sidebar-icon {
        transform: scale(1.1) !important;
    }

    /* Navigation text animations */
    .sidebar-nav-item:hover .nav-text {
        font-weight: 600 !important;
    }

    /* Custom scrollbar for sidebar */
    .q-drawer .q-scrollarea__content::-webkit-scrollbar {
        width: 6px !important;
    }

    .q-drawer .q-scrollarea__content::-webkit-scrollbar-track {
        background: transparent !important;
    }

    .q-drawer .q-scrollarea__content::-webkit-scrollbar-thumb {
        background-color: #cbd5e1 !important;
        border-radius: 3px !important;
    }

    .q-drawer .q-scrollarea__content::-webkit-scrollbar-thumb:hover {
        background-color: #94a3b8 !important;
    }

    /* Group headers styling */
    .sidebar-group-header {
        margin-top: 16px !important;
        margin-bottom: 8px !important;
        letter-spacing: 0.05em !important;
        border-bottom: 1px solid #e2e8f0 !important;
        padding-bottom: 4px !important;
    }

    /* Compact navigation items */
    .sidebar-nav-compact {
        padding: 8px 12px !important;
        margin: 2px 0 !important;
        border-radius: 6px !important;
    }

    .sidebar-nav-compact:hover {
        transform: translateX(2px) !important;
        box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08) !important;
    }

    /* Tooltip styling improvements */
    .q-tooltip {
        font-size: 12px !important;
        max-width: 200px !important;
        line-height: 1.4 !important;
    }
    </style>
    """)


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        title=f"{APP_NAME} - AI Development Platform",
        port=8080,  # Changed from 8081 to match Docker expose
        host="0.0.0.0",  # Important for Docker containers
        show=False,
        reload=False,  # Disable reload in production
        storage_secret=app_settings.SECRET_KEY,  # Enable secure storage for sessions
    )
