"""
Header Project Selector component.
A compact project selector for the main navigation header.
"""

from typing import Optional

from langfuse_k8s.playground.core.services.global_state import global_state
from nicegui import ui


class HeaderProjectSelector:
    """Compact project selector for the header navigation."""

    def __init__(self):
        self.project_select: Optional[ui.select] = None

        # Register with global state to get updates
        global_state.register_project_change_callback(self._on_global_project_change)

    def _on_global_project_change(self, project_name: Optional[str]):
        """Handle project changes from global state."""
        try:
            if (
                self.project_select
                and hasattr(self.project_select, "value")
                and self.project_select.value != project_name
            ):
                self.project_select.value = project_name
                self.project_select.update()
        except Exception as e:
            print(f"Warning: Could not update header project selector: {e}")

    def build_ui(self):
        """Build the compact project selector UI for header."""
        projects = global_state.get_available_projects()
        current_project = global_state.get_current_project()

        # If no current project, set the first one as default
        if not current_project and projects:
            global_state.set_current_project(projects[0], notify=True)
            current_project = projects[0]

        self.project_select = (
            ui.select(
                projects,
                label="Project",
                value=current_project,
            )
            .classes("bg-white text-slate-700 rounded-lg shadow-md")
            .style("min-width: 220px; padding: 8px 12px;")
            .props("outlined dense")
        )

        def on_project_change(e):
            """Handle project selection change."""
            global_state.set_current_project(e.value, notify=True)
            ui.notify(f"Switched to project: {e.value}", type="positive")

        self.project_select.on_value_change(on_project_change)

        return self.project_select


def create_header_project_selector():
    """Create and return a header project selector instance."""
    return HeaderProjectSelector()
