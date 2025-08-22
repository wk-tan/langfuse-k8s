"""
ProjectSelector component for prompt playground.
Handles project selection and prompt selection with automatic updates.
"""

from typing import Callable, Dict, List, Optional

from langfuse_k8s.playground.config.settings import app_settings
from langfuse_k8s.playground.core.services.project_service import (
    load_datasets_for_project,
    load_prompts_for_project,
)
from nicegui import ui


class ProjectSelector:
    """Component for selecting projects and prompts."""

    def __init__(
        self,
        on_project_change: Optional[Callable[[str], None]] = None,
        on_prompt_change: Optional[Callable[[str, str], None]] = None,
    ):
        """
        Initialize ProjectSelector component.

        Args:
            on_project_change: Callback when project changes, receives project_name
            on_prompt_change: Callback when prompt changes, receives (project_name, prompt_name)
        """
        # Current selections
        self.current_project: Optional[str] = None
        self.current_prompt: Optional[str] = None

        # Available options
        self.prompt_options: Dict[str, str] = {}
        self.dataset_options: Dict[str, str] = {}

        # Callbacks
        self.on_project_change = on_project_change
        self.on_prompt_change = on_prompt_change

        # UI elements
        self.project_select: Optional[ui.select] = None
        self.prompt_select: Optional[ui.select] = None

    def get_available_projects(self) -> List[str]:
        """Get list of available project names."""
        return list(app_settings.get_langfuse_config().keys())

    def refresh_prompts_for_project(self, project_name: str):
        """Refresh prompt options for the given project."""
        if not project_name:
            self.prompt_options = {}
            self.dataset_options = {}
            return

        try:
            self.prompt_options = load_prompts_for_project(project_name)
            self.dataset_options = load_datasets_for_project(project_name)

            # Update UI if prompt_select exists
            if self.prompt_select:
                self.prompt_select.options = self.prompt_options
                self.prompt_select.update()

        except Exception as e:
            print(f"Error loading prompts for project {project_name}: {e}")
            self.prompt_options = {}
            self.dataset_options = {}

    def set_project(self, project_name: Optional[str]):
        """Set the current project programmatically."""
        if project_name == self.current_project:
            return

        self.current_project = project_name
        self.current_prompt = None  # Clear prompt when project changes

        if project_name:
            self.refresh_prompts_for_project(project_name)

        # Update UI
        if self.project_select:
            self.project_select.value = project_name

        if self.prompt_select:
            self.prompt_select.value = None

        # Notify parent
        if self.on_project_change and project_name is not None:
            self.on_project_change(project_name)

    def set_prompt(self, prompt_name: Optional[str]):
        """Set the current prompt programmatically."""
        if prompt_name == self.current_prompt:
            return

        self.current_prompt = prompt_name

        # Update UI
        if self.prompt_select:
            self.prompt_select.value = prompt_name

        # Notify parent
        if self.on_prompt_change and self.current_project and prompt_name:
            self.on_prompt_change(self.current_project, prompt_name)

    def build_ui(self):
        """Build the project and prompt selector UI."""
        # Project and Prompt selection row (1:5 ratio)
        with ui.row().classes("w-full gap-4 mb-4"):
            self.project_select = ui.select(
                self.get_available_projects(),
                label="Project",
                value=self.current_project,
            ).classes("w-48")  # Fixed width for project (short)

            def on_project_ui_change(e):
                self.current_project = e.value
                self.current_prompt = None  # Clear prompt selection

                # Update prompt options
                if e.value:
                    self.refresh_prompts_for_project(e.value)
                else:
                    self.prompt_options = {}
                    self.dataset_options = {}

                # Update prompt dropdown
                if self.prompt_select:
                    self.prompt_select.options = self.prompt_options
                    self.prompt_select.value = None
                    self.prompt_select.update()

                # Notify parent
                if self.on_project_change:
                    self.on_project_change(e.value)

            self.project_select.on_value_change(on_project_ui_change)

            self.prompt_select = ui.select(
                self.prompt_options,  # Will be populated when project is selected
                label="Select Prompt",
                value=self.current_prompt,
            ).classes("flex-1")  # Takes remaining space (long)

            def on_prompt_ui_change(e):
                self.current_prompt = e.value

                # Notify parent
                if self.on_prompt_change and self.current_project and e.value:
                    self.on_prompt_change(self.current_project, e.value)

            self.prompt_select.on_value_change(on_prompt_ui_change)

    def get_current_selection(self) -> Dict[str, Optional[str]]:
        """Get the current project and prompt selection."""
        return {
            "project": self.current_project,
            "prompt": self.current_prompt,
        }

    def get_dataset_options(self) -> Dict[str, str]:
        """Get dataset options for the current project."""
        return self.dataset_options.copy()
