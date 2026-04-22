"""
Cache Manager Page for Pulsifi Prompt Lab.
Manages document caches with create, delete, and list operations.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from langfuse_k8s.playground.config.settings import cache_settings
from langfuse_k8s.playground.core.services.cache_service import cache_service
from nicegui import ui


class CachePage:
    """NiceGUI component for cache management interface."""

    def __init__(self):
        """Initialize CachePage component."""
        # State
        self.cache_list: List[Dict[str, Any]] = []
        self.selected_document: Optional[str] = None
        self.selected_model: str = cache_settings.GEMINI_MODEL

        # UI elements
        self.document_select: Optional[ui.select] = None
        self.model_select: Optional[ui.select] = None
        self.cache_table_container: Optional[ui.column] = None
        self._running_notification: Optional[Any] = None

    def load_cache_list(self):
        """Load cache list from cache manager."""
        try:
            self.cache_list = cache_service.get_cache_list()
            self.rebuild_cache_table()
            ui.notify(f"Loaded {len(self.cache_list)} cache entries", type="positive")
        except Exception as e:
            ui.notify(f"Error loading caches: {str(e)}", type="negative")
            self.cache_list = []
            self.rebuild_cache_table()

    def load_gcs_files(self):
        """Load available files from GCS."""
        try:
            files = cache_service.storage_client.list_gcs_files()
            if self.document_select:
                self.document_select.options = files
                self.document_select.update()
            ui.notify(f"Loaded {len(files)} documents from GCS", type="positive")
        except Exception as e:
            ui.notify(f"Error loading GCS files: {str(e)}", type="negative")

    def create_cache(self):
        """Create or refresh cache from selected document."""
        if not self.selected_document:
            ui.notify("Please select a document", type="warning")
            return

        # Show running notification
        self._running_notification = ui.notification(
            f"Creating cache for {self.selected_document}...", type="ongoing"
        )

        # Use timer to delay execution
        ui.timer(0.1, lambda: self._execute_cache_creation(), once=True)

    def _execute_cache_creation(self):
        """Execute cache creation after notification is shown."""
        try:
            if not self.selected_document:
                raise ValueError("No document selected")
            result = cache_service.create_cache(
                self.selected_document, self.selected_model
            )

            # Dismiss notification
            if self._running_notification:
                self._running_notification.dismiss()

            if "✅" in result:
                ui.notify(result, type="positive")
                # Refresh cache list after successful creation
                self.load_cache_list()

                # Also trigger update for playground cache dropdown if it exists
                ui.run_javascript("""
                    // Try to refresh playground cache dropdown if on same page
                    if (window.refresh_playground_cache) {
                        window.refresh_playground_cache();
                    }
                """)
            else:
                ui.notify(result, type="negative")

        except Exception as e:
            if self._running_notification:
                self._running_notification.dismiss()
            ui.notify(f"Error creating cache: {str(e)}", type="negative")

    def delete_cache(self, cache_key: str, display_name: str):
        """Delete cache with confirmation dialog."""
        with ui.dialog() as dialog:
            with ui.card():
                ui.markdown("### ⚠️ Confirm Cache Deletion")
                ui.markdown(
                    f"Are you sure you want to delete cache:**{display_name}**?"
                )
                ui.markdown(f"Cache Key: `{cache_key}`")
                ui.markdown("*This action cannot be undone.*")

                with ui.row().classes("w-full justify-end mt-4 gap-2"):
                    ui.button("Cancel", on_click=dialog.close).props("flat").classes(
                        "text-gray-600 hover:bg-gray-100 rounded transition-colors"
                    )
                    ui.button(
                        "🗑️ Delete Cache",
                        on_click=lambda: self._execute_cache_deletion(
                            cache_key, dialog
                        ),
                    ).classes(
                        "bg-red-500 hover:bg-red-600 text-white rounded-lg transition-colors"
                    )

        dialog.open()

    def _execute_cache_deletion(self, cache_key: str, dialog):
        """Execute cache deletion."""
        try:
            result = cache_service.delete_cache(cache_key)
            dialog.close()

            if "✅" in result:
                ui.notify(result, type="positive")
                # Refresh cache list after successful deletion
                self.load_cache_list()

                # Also trigger update for playground cache dropdown if it exists
                ui.run_javascript("""
                    // Try to refresh playground cache dropdown if on same page
                    if (window.refresh_playground_cache) {
                        window.refresh_playground_cache();
                    }
                """)
            else:
                ui.notify(result, type="negative")

        except Exception as e:
            dialog.close()
            ui.notify(f"Error deleting cache: {str(e)}", type="negative")

    def format_datetime(self, dt) -> str:
        """Format datetime for display."""
        if hasattr(dt, "isoformat"):
            return dt.isoformat()
        return str(dt)

    def get_cache_status_icon(self, cache_info: Dict[str, Any]) -> str:
        """Get status icon for cache entry."""
        try:
            expire_time = cache_info["datetime"]["expire_at"]
            current_time = datetime.now(
                expire_time.tzinfo if hasattr(expire_time, "tzinfo") else None
            )

            if hasattr(expire_time, "replace"):
                # It's a datetime object
                if current_time < expire_time:
                    return "✅"  # Active
                else:
                    return "⚠️"  # Expired
            return "📄"  # Unknown status
        except Exception:
            return "📄"  # Default icon

    def rebuild_cache_table(self):
        """Rebuild the cache list table."""
        if not self.cache_table_container:
            return

        self.cache_table_container.clear()

        with self.cache_table_container:
            if not self.cache_list:
                ui.markdown(
                    "*No caches found. Create a cache from a document to get started.*"
                ).classes("text-gray-400 italic text-center p-8")
                return

            # Cache entries
            for i, cache_info in enumerate(self.cache_list):
                cache_key = cache_info["key"]
                metadata = cache_info["metadata"]
                datetime_info = cache_info["datetime"]

                display_name = metadata["document"]
                model_name = metadata["model"].split("/")[-1]  # Get model name only
                status_icon = self.get_cache_status_icon(cache_info)

                with ui.card().classes("w-full mb-3 p-4"):
                    with ui.row().classes("w-full justify-between items-start"):
                        # Left side - Main info
                        with ui.column().classes("flex-1"):
                            with ui.row().classes("items-center gap-2 mb-2"):
                                ui.label(status_icon).classes("text-lg")
                                ui.markdown(f"**{display_name}**").classes(
                                    "text-lg text-blue-700 m-0"
                                )

                            # Show dropdown format preview
                            short_key = (
                                cache_key.split("/")[-1]
                                if "/" in cache_key
                                else cache_key
                            )
                            ui.label(
                                f"Dropdown Display: {display_name} - {short_key}"
                            ).classes(
                                "text-sm bg-gray-100 px-2 py-1 rounded font-mono text-gray-700 mb-2"
                            )

                            with ui.row().classes("gap-4 text-sm text-gray-600"):
                                ui.label(f"Model: {model_name}").classes(
                                    "bg-blue-100 px-2 py-1 rounded text-blue-700"
                                )
                                ui.label(
                                    f"Created: {self.format_datetime(datetime_info['created_at'])}"
                                ).classes("font-mono")

                            ui.label(
                                f"Expires: {self.format_datetime(datetime_info['expire_at'])}"
                            ).classes("text-xs text-gray-500 font-mono mt-1")

                        # Right side - Actions
                        with ui.column().classes("gap-2"):
                            ui.button(
                                "🗑️ Delete",
                                on_click=lambda e, key=cache_key, name=display_name: (
                                    self.delete_cache(key, name)
                                ),
                            ).props("dense").classes(
                                "bg-red-100 hover:bg-red-200 text-red-700 rounded transition-colors"
                            )

                    # Cache key (expandable)
                    with ui.expansion("Show Cache Key", icon="key").props("dense"):
                        with ui.card().classes("bg-gray-50 p-3"):
                            ui.label(cache_key).classes("font-mono text-xs break-all")
                            ui.button(
                                "📋 Copy Key",
                                on_click=lambda e, key=cache_key: (
                                    self._copy_to_clipboard(key)
                                ),
                            ).props("dense flat").classes(
                                "mt-2 text-blue-600 hover:bg-blue-50 rounded"
                            )

    def _copy_to_clipboard(self, text: str):
        """Copy text to clipboard."""
        ui.run_javascript(f"navigator.clipboard.writeText(`{text}`)")
        ui.notify("Copied to clipboard!", type="positive")

    def build_ui(self):
        """Build the cache page UI."""
        with ui.column().classes("w-full gap-4"):
            # Removed redundant header - using main navigation instead

            # Create/Refresh Cache Section
            with ui.card().classes("w-full"):
                ui.markdown("## 📄 Load/Refresh Cache").classes("mb-4 text-blue-700")

                with ui.row().classes("w-full gap-4"):
                    # Document selection
                    self.document_select = ui.select(
                        [],
                        label="📁 Select Document from GCS",
                        with_input=True,
                    ).classes("flex-1")

                    def on_document_change(e):
                        self.selected_document = e.value

                    self.document_select.on_value_change(on_document_change)

                    # Model selection
                    self.model_select = ui.select(
                        cache_settings.MODELS,
                        label="🏷️ Model",
                        value=self.selected_model,
                    ).classes("w-64")

                    def on_model_change(e):
                        self.selected_model = e.value

                    self.model_select.on_value_change(on_model_change)

                with ui.row().classes("w-full gap-2 mt-4"):
                    ui.button("🔄 Refresh Files", on_click=self.load_gcs_files).classes(
                        "bg-gray-500 hover:bg-gray-600 text-white rounded-lg transition-colors"
                    )

                    ui.button(
                        "⚡ Create/Refresh Cache", on_click=self.create_cache
                    ).classes(
                        "bg-black hover:bg-gray-800 text-white rounded-lg transition-colors"
                    )

            # Cache List Section
            with ui.card().classes("w-full"):
                with ui.row().classes("w-full justify-between items-center mb-4"):
                    ui.markdown("## 📋 Cache List").classes("m-0 text-blue-700")
                    ui.button(
                        "🔄 Refresh Cache List", on_click=self.load_cache_list
                    ).classes(
                        "bg-blue-500 hover:bg-blue-600 text-white rounded-lg transition-colors"
                    )

                # Cache table container
                self.cache_table_container = ui.column().classes("w-full")

                # Initial load
                self.rebuild_cache_table()

    def on_mount(self):
        """Called when page is mounted - load initial data."""
        self.load_cache_list()
        self.load_gcs_files()


def create_cache_page():
    """Create and return cache page instance."""
    cache_page = CachePage()
    cache_page.build_ui()
    return cache_page
