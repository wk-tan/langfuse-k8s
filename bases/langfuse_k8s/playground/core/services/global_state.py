"""
Global state manager for user-specific project selection across pages.
Simplified to handle only project selection, with on-demand data loading.
Properly isolates state and callbacks per user session.
"""

from typing import Any, Callable, Dict, List, Optional

from langfuse_k8s.playground.config.settings import app_settings
from nicegui import app


class GlobalStateManager:
    """Manages global application state with user-specific isolation."""

    def __init__(self):
        # User-specific callbacks stored per user session
        # Format: {user_id: [callback1, callback2, ...]}
        self._user_callbacks: Dict[str, List[Callable[[Optional[str]], None]]] = {}

    def _get_current_user_id(self) -> str:
        """Get the current user's unique identifier."""
        try:
            user_info = app.storage.user.get("user_info", {})
            user_email = user_info.get("email", "anonymous")

            # Try to get client ID if context is available
            client_id = "unknown"
            try:
                if (
                    hasattr(app, "context")
                    and app.context  # pyright: ignore
                    and hasattr(app.context, "client")  # pyright: ignore
                    and app.context.client  # pyright: ignore
                ):
                    client_id = getattr(app.context.client, "id", "unknown")  # pyright: ignore
            except (AttributeError, RuntimeError):
                # Context not available during initialization - use fallback
                client_id = "init"

            return f"{user_email}:{client_id}"
        except Exception as e:
            print(f"Warning: Could not generate user ID: {e}")
            # Fallback to basic email-only identification
            try:
                user_info = app.storage.user.get("user_info", {})
                user_email = user_info.get("email", "anonymous")
                return f"{user_email}:fallback"
            except Exception:
                return "anonymous:fallback"

    def _get_user_cache_key(self, key: str) -> str:
        """Generate user-specific cache key."""
        user_id = self._get_current_user_id()
        return f"{user_id}:{key}"

    def _get_user_cache(self, key: str, default=None):
        """Get user-specific cached data."""
        cache_key = self._get_user_cache_key(key)
        return app.storage.general.get(cache_key, default)

    def _set_user_cache(self, key: str, value):
        """Set user-specific cached data."""
        cache_key = self._get_user_cache_key(key)
        app.storage.general[cache_key] = value

    def register_project_change_callback(
        self, callback: Callable[[Optional[str]], None]
    ):
        """Register a callback for project changes for the current user."""
        user_id = self._get_current_user_id()
        if user_id not in self._user_callbacks:
            self._user_callbacks[user_id] = []
        self._user_callbacks[user_id].append(callback)

    def get_available_projects(self) -> List[str]:
        """Get list of available project names."""
        return list(app_settings.get_langfuse_config().keys())

    def get_current_project(self) -> Optional[str]:
        """Get the current selected project."""
        return self._get_user_cache("current_project")

    def set_current_project(self, project_name: Optional[str], notify=True):
        """Set the current project."""
        old_project = self.get_current_project()

        if project_name == old_project:
            return

        # Update current project selection
        self._set_user_cache("current_project", project_name)

        # Notify callbacks (only for the current user)
        if notify:
            user_id = self._get_current_user_id()
            user_callbacks = self._user_callbacks.get(user_id, [])
            for callback in user_callbacks:
                try:
                    callback(project_name)
                except Exception as e:
                    print(f"Error in project change callback for user {user_id}: {e}")
                    # Continue with other callbacks - don't let one failure stop others
                    continue

    def cleanup_user_callbacks(self, user_id: Optional[str] = None):
        """Clean up callbacks for a specific user or current user."""
        target_user_id = user_id or self._get_current_user_id()
        if target_user_id in self._user_callbacks:
            del self._user_callbacks[target_user_id]
            print(f"Cleaned up callbacks for user: {target_user_id}")

    def get_user_stats(self) -> Dict[str, int]:
        """Get statistics about registered users (for debugging)."""
        return {
            user_id: len(callbacks)
            for user_id, callbacks in self._user_callbacks.items()
        }

    def debug_current_user(self) -> Dict[str, Any]:
        """Get debug information about the current user."""
        user_id = self._get_current_user_id()
        current_project = self.get_current_project()
        callback_count = len(self._user_callbacks.get(user_id, []))

        return {
            "user_id": user_id,
            "current_project": current_project,
            "callback_count": callback_count,
            "total_users": len(self._user_callbacks),
        }


# Global singleton instance
global_state = GlobalStateManager()
