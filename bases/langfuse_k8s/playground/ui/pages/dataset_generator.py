"""
Refactored Dataset Generator Page for Pulsifi Prompt Lab.

A wizard-style interface broken down into manageable components:
- Main orchestrator class (DatasetGeneratorWizard) - REFACTORED TO USE HANDLERS
- Individual step classes for each page
- Service handler classes for business logic
- UI utility classes for complex components

This replaces the monolithic 1000+ line single class with a modular structure.
"""

from typing import Any, Dict, List, Optional, Set

from langfuse_k8s.playground.core.auth.manager import auth_manager
from langfuse_k8s.playground.core.services.dataset_export_handler import (
    DatasetExportHandler,
)
from langfuse_k8s.playground.core.services.dataset_prompt_handler import (
    DatasetPromptHandler,
)
from langfuse_k8s.playground.core.services.dataset_selection_handler import (
    DatasetSelectionHandler,
)
from langfuse_k8s.playground.core.services.dataset_validation_handler import (
    DatasetValidationHandler,
)
from langfuse_k8s.playground.core.services.dataset_variable_handler import (
    DatasetVariableHandler,
)
from langfuse_k8s.playground.core.services.global_state import global_state
from langfuse_k8s.playground.core.services.project_service import (
    load_datasets_for_project,
    load_prompts_for_project,
)

# Import our step classes and UI utilities
from langfuse_k8s.playground.ui.pages.dataset_generator_steps import (
    DatasetGenerationStep,
    DatasetSelectionStep,
    PromptSelectionStep,
    ValidationStep,
    VariableMappingStep,
)
from nicegui import app, ui

from .dataset_generator_ui import DatasetGeneratorUI


class DatasetGeneratorWizard:
    """Main orchestrator for the dataset generator wizard interface."""

    def __init__(self):
        # Step state management
        self.current_step = 1
        self.total_steps = 5

        # Data state (project handled by global state)
        self.selected_prompts: Set[str] = set()
        self.selected_dataset: Optional[str] = None
        self.selected_dataset_runs: Dict[
            str, str
        ] = {}  # prompt_name -> selected_run_name
        self.available_dataset_runs: Dict[
            str, List[str]
        ] = {}  # prompt_name -> [run_names]
        self.validation_results: Dict[str, Any] = {}
        self.variable_mappings: Dict[str, str] = {}

        # Variable grouping settings
        self.group_variables_enabled: bool = False
        self.group_variable_name: str = ""

        # Register with global state for project changes
        global_state.register_project_change_callback(self.on_project_change)

        # Prompt version tracking
        self.selected_prompt_versions: Dict[str, str] = {}  # prompt_name -> version
        self.available_prompt_versions: Dict[
            str, List[str]
        ] = {}  # prompt_name -> [versions]

        # Dynamic data from Langfuse
        self.available_prompts: Dict[str, str] = {}  # Updated from Langfuse
        self.available_datasets: Dict[str, str] = {}  # Updated from Langfuse

        # Generated data management
        self.generated_data: List[Dict[str, Any]] = []
        self.new_dataset_name: str = "generated_insights_dataset"
        self.new_dataset_description: str = "Auto-generated dataset from prompt outputs"

        # Original dataset variables selection
        self.available_original_variables: Set[str] = set()
        self.selected_original_variables: Set[str] = set()

        # Cache for dataset info to avoid redundant API calls
        self.cached_dataset_info: Dict[str, Any] = {}

        # UI elements
        self.step_indicator: Optional[ui.row] = None
        self.content_container: Optional[ui.column] = None
        self.navigation_buttons: Optional[ui.row] = None
        self.project_select: Optional[ui.select] = None
        self.prompt_selection_container: Optional[ui.column] = None
        self.dataset_info_container: Optional[ui.column] = None
        self.validation_container: Optional[ui.column] = None
        self.validation_button: Optional[ui.button] = (
            None  # Add validation button reference
        )
        self.dataset_select: Optional[ui.select] = None  # Add dataset select reference
        self.mapping_inputs: Dict[str, ui.input] = {}
        self.group_checkbox: Optional[ui.checkbox] = None
        self.group_name_input: Optional[ui.input] = None
        self.preview_container: Optional[ui.column] = None
        self.preview_button: Optional[ui.button] = None  # Preview generation button
        self._validation_notification: Optional[ui.notification] = (
            None  # Add validation notification reference
        )
        self._generation_notification: Optional[ui.notification] = None
        self._dataset_generation_notification: Optional[ui.notification] = None
        self.generate_button: Optional[ui.button] = None

        # Initialize service handlers
        self.prompt_handler = DatasetPromptHandler(self)
        self.selection_handler = DatasetSelectionHandler(self)
        self.validation_handler = DatasetValidationHandler(self)
        self.variable_handler = DatasetVariableHandler(self)
        self.export_handler = DatasetExportHandler(self)

        # Initialize step classes and UI utilities
        self.steps = {
            1: PromptSelectionStep(self),
            2: DatasetSelectionStep(self),
            3: ValidationStep(self),
            4: VariableMappingStep(self),
            5: DatasetGenerationStep(self),
        }
        self.ui_utils = DatasetGeneratorUI(self)

        # Initialize with current project state
        current_project = global_state.get_current_project()
        if current_project:
            self.on_project_change(current_project)

        # Simple session-based caching - always start fresh when page is loaded
        self.clear_wizard_state()  # Always start fresh, no persistent cache across page loads

    def _get_user_session_key(self, key: str) -> str:
        """Generate user-specific, project-specific session key for wizard state."""
        try:
            user_info = app.storage.user.get("user_info", {})
            user_email = user_info.get("email", "anonymous")

            # Get current project name to make state project-specific
            current_project = global_state.get_current_project() or "no_project"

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
                # Context not available - use fallback
                client_id = "session"

            return f"dataset_wizard:{user_email}:{client_id}:{current_project}:{key}"
        except Exception as e:
            print(f"Warning: Could not generate session key: {e}")
            current_project = global_state.get_current_project() or "no_project"
            return f"dataset_wizard:anonymous:fallback:{current_project}:{key}"

    def save_wizard_state(self):
        """Save minimal wizard state for within-session step navigation only."""
        try:
            # Light caching - only save basic state for step navigation within same session
            if self.current_step > 1 or self.selected_prompts:
                state = {
                    "current_step": self.current_step,
                    "selected_prompts": list(self.selected_prompts),
                    "selected_dataset": self.selected_dataset,
                    "selected_dataset_runs": self.selected_dataset_runs,
                }

                # Save to light session storage (not persistent across page loads)
                session_key = self._get_user_session_key("temp_state")
                app.storage.user[session_key] = state
        except Exception as e:
            print(f"Error saving wizard state: {e}")

    def load_wizard_state(self):
        """Load wizard state from user session."""
        try:
            session_key = self._get_user_session_key("state")
            saved_state = app.storage.user.get(session_key)

            if saved_state:
                # Restore state
                self.current_step = saved_state.get("current_step", 1)
                self.selected_prompts = set(saved_state.get("selected_prompts", []))
                self.selected_dataset = saved_state.get("selected_dataset")
                self.selected_dataset_runs = saved_state.get(
                    "selected_dataset_runs", {}
                )
                self.selected_prompt_versions = saved_state.get(
                    "selected_prompt_versions", {}
                )
                self.variable_mappings = saved_state.get("variable_mappings", {})
                self.new_dataset_name = saved_state.get(
                    "new_dataset_name", "generated_insights_dataset"
                )
                self.new_dataset_description = saved_state.get(
                    "new_dataset_description",
                    "Auto-generated dataset from prompt outputs",
                )
                self.selected_original_variables = set(
                    saved_state.get("selected_original_variables", [])
                )

                print(
                    f"Loaded wizard state: step {self.current_step}, {len(self.selected_prompts)} prompts selected"
                )
        except Exception as e:
            print(f"Error loading wizard state: {e}")

    def clear_wizard_state(self):
        """Clear saved wizard state (e.g., after successful completion)."""
        try:
            session_key = self._get_user_session_key("state")
            if session_key in app.storage.user:
                del app.storage.user[session_key]
                print("Cleared wizard state")
        except Exception as e:
            print(f"Error clearing wizard state: {e}")

    def debug_wizard_state(self) -> Dict[str, Any]:
        """Get debug information about wizard state (for troubleshooting)."""
        session_key = self._get_user_session_key("state")
        saved_state = app.storage.user.get(session_key, {})

        return {
            "user_session_key": session_key,
            "current_step": self.current_step,
            "selected_prompts_count": len(self.selected_prompts),
            "selected_dataset": self.selected_dataset,
            "has_saved_state": bool(saved_state),
            "saved_step": saved_state.get("current_step", "none"),
        }

    def on_project_change(self, project_name: Optional[str]):
        """Handle project change from global state."""
        try:
            # Clear selections when project changes
            self.selected_prompts.clear()
            self.selected_dataset = None
            self.selected_dataset_runs.clear()
            self.available_dataset_runs.clear()
            self.cached_dataset_info.clear()

            # Clear prompt version data to prevent cross-project contamination
            self.available_prompt_versions.clear()
            self.selected_prompt_versions.clear()

            # Update available options by loading on-demand
            try:
                if project_name:
                    self.available_prompts = load_prompts_for_project(project_name)
                    self.available_datasets = load_datasets_for_project(project_name)
                else:
                    self.available_prompts = {}
                    self.available_datasets = {}
            except Exception as e:
                print(f"Warning: Could not load project data: {e}")
                self.available_prompts = {}
                self.available_datasets = {}

            # Refresh UI based on current step
            try:
                if self.current_step == 1:
                    try:
                        self.prompt_handler.rebuild_prompt_selection()
                    except Exception as e:
                        print(f"Warning: Could not rebuild prompt selection: {e}")
                elif self.current_step == 2 and self._is_ui_element_valid(
                    self.dataset_select
                ):
                    # Update dataset select dropdown
                    self.dataset_select.options = self.available_datasets  # pyright: ignore
                    self.dataset_select.value = None  # pyright: ignore
                    self.dataset_select.update()  # pyright: ignore
            except Exception as e:
                print(f"Warning: Could not update dataset generator UI: {e}")

        except Exception as e:
            print(f"Error in dataset generator project change callback: {e}")

    @property
    def selected_project(self) -> Optional[str]:
        """Get current project from global state."""
        return global_state.get_current_project()

    def build_ui(self):
        """Build the complete UI."""
        # Page styling
        ui.query("body").style(
            "margin: 0; padding: 16px; font-family: system-ui; background: linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%);"
        )

        with (
            ui.column()
            .classes("w-full mx-auto gap-4")
            .style("max-width: 100%; width: 100%")
        ):
            # Step indicator
            self.ui_utils.create_step_indicator()

            # Main content container
            self.content_container = ui.column().classes("w-full mt-1")

            # Initial content
            with self.content_container:
                self.steps[self.current_step].create_ui()

            # Navigation buttons
            self.navigation_buttons = ui.row().classes("w-full")
            with self.navigation_buttons:
                self.ui_utils.create_navigation_buttons()

    def rebuild_ui(self):
        """Rebuild the entire UI for the current step."""
        if self.content_container:
            self.content_container.clear()

        if self.navigation_buttons:
            self.navigation_buttons.clear()

        # Recreate step indicator
        if self.step_indicator:
            self.step_indicator.clear()
            with self.step_indicator:
                self.ui_utils.create_step_indicator()

        # Recreate content based on current step
        with self.content_container:  # pyright: ignore
            self.steps[self.current_step].create_ui()

        # Recreate navigation
        with self.navigation_buttons:  # pyright: ignore
            self.ui_utils.create_navigation_buttons()

    # Navigation methods
    def go_next_step(self):
        """Navigate to next step with validation for step 1 and 4."""
        # Special validation for step 1 (prompt selection)
        if self.current_step == 1:
            if not self.prompt_handler.validate_selected_prompt_versions():
                return  # Stay on current step if validation fails

        # Special validation for step 4 (variable mapping)
        elif self.current_step == 4:
            if not self.variable_handler.validate_and_format_variables():
                return  # Stay on current step if validation fails

            # Show processing notification immediately and delay UI rebuild
            ui.notify(
                "🔄 Running cross-join data generation, this may take a while...",
                type="info",
                timeout=10000,  # 10 seconds timeout
            )

            # Use timer to delay navigation so notification shows first
            ui.timer(0.1, lambda: self._proceed_to_next_step(), once=True)
            return

        # Normal navigation for other steps
        if self.current_step < self.total_steps:
            self.current_step += 1
            self.save_wizard_state()  # Save state after navigation
            self.rebuild_ui()

    def _proceed_to_next_step(self):
        """Internal method to proceed to next step after notification delay."""
        if self.current_step < self.total_steps:
            self.current_step += 1
            self.save_wizard_state()  # Save state after navigation
            self.rebuild_ui()

    def go_previous_step(self):
        """Navigate to previous step."""
        if self.current_step > 1:
            self.current_step -= 1
            self.save_wizard_state()  # Save state after navigation
            self.rebuild_ui()

    def can_proceed_to_next_step(self) -> bool:
        """Check if user can proceed to next step."""
        return self.steps[self.current_step].can_proceed()

    def update_navigation_buttons(self):
        """Update navigation button states without full rebuild."""
        if self.navigation_buttons:
            self.navigation_buttons.clear()
            with self.navigation_buttons:
                self.ui_utils.create_navigation_buttons()

    # Delegated methods - All business logic handled by service handlers

    # Prompt methods - delegated to prompt_handler
    def load_prompt_versions_for_project(self, project_name: str):
        """Load prompt versions from Langfuse for the selected project."""
        return self.prompt_handler.load_prompt_versions_for_project(project_name)

    def rebuild_prompt_selection(self):
        """Rebuild the prompt selection UI."""
        return self.prompt_handler.rebuild_prompt_selection()

    def toggle_prompt_selection(self, prompt: str, selected: bool):
        """Toggle prompt selection."""
        return self.prompt_handler.toggle_prompt_selection(prompt, selected)

    def select_all_prompts(self):
        """Select all available prompts."""
        return self.prompt_handler.select_all_prompts()

    def clear_all_prompts(self):
        """Clear all prompt selections."""
        return self.prompt_handler.clear_all_prompts()

    def validate_selected_prompt_versions(self) -> bool:
        """Validate that all selected prompt versions still exist in Langfuse."""
        return self.prompt_handler.validate_selected_prompt_versions()

    def _is_ui_element_valid(self, element) -> bool:
        """Check if a UI element is still valid and can be safely updated."""
        return self.prompt_handler._is_ui_element_valid(element)

    # Dataset selection methods - delegated to selection_handler
    def get_cached_dataset_info(self, dataset_id: str) -> Dict[str, Any]:
        """Get dataset info with caching to avoid redundant API calls."""
        return self.selection_handler.get_cached_dataset_info(dataset_id)

    def clear_dataset_cache(self):
        """Clear the dataset info cache when project/dataset changes."""
        return self.selection_handler.clear_dataset_cache()

    def show_dataset_info(self, dataset_id: str):
        """Show information about the selected dataset."""
        return self.selection_handler.show_dataset_info(dataset_id)

    def load_dataset_runs_for_selected_prompts(self, dataset_name: str):
        """Load available dataset runs for the selected prompts."""
        return self.selection_handler.load_dataset_runs_for_selected_prompts(
            dataset_name
        )

    def show_dataset_runs_selection(self):
        """Show dataset runs selection UI for selected prompts."""
        return self.selection_handler.show_dataset_runs_selection()

    # Validation methods - delegated to validation_handler
    def run_validation(self):
        """Run validation check using the service."""
        return self.validation_handler.run_validation()

    def show_validation_results(self):
        """Show validation results."""
        return self.validation_handler.show_validation_results()

    # Variable methods - delegated to variable_handler
    def reset_variable_names(self):
        """Reset all variable mappings."""
        return self.variable_handler.reset_variable_names()

    def validate_and_format_variables(self) -> bool:
        """Validate and format variable names when leaving step 4."""
        return self.variable_handler.validate_and_format_variables()

    def format_variable_name_strict(self, value: str) -> str:
        """Format variable name to be valid: lowercase, underscores, starts with letter."""
        return self.variable_handler.format_variable_name_strict(value)

    # Export methods - delegated to export_handler
    def generate_preview_data(self):
        """Generate preview data by collecting outputs from selected prompts."""
        return self.export_handler.generate_preview_data()

    def create_expandable_preview(self):
        """Delegate to UI utilities."""
        self.ui_utils.create_expandable_preview()

    def prepare_final_dataset_data(self):
        """Merge generated data with selected original variables."""
        return self.export_handler.prepare_final_dataset_data()

    def generate_and_save_dataset(self):
        """Generate and save dataset to Langfuse with error handling."""
        return self.export_handler.generate_and_save_dataset()

    def show_dataset_exists_dialog(self):
        """Show dialog for handling existing dataset name."""
        return self.export_handler.show_dataset_exists_dialog()

    def proceed_with_replacement(self, dialog):
        """Proceed with replacing the existing dataset."""
        return self.export_handler.proceed_with_replacement(dialog)

    def choose_different_name(self, dialog):
        """Let user choose a different name."""
        return self.export_handler.choose_different_name(dialog)

    def replace_existing_dataset(self, dialog):
        """Replace the existing dataset (deprecated - kept for compatibility)."""
        return self.export_handler.replace_existing_dataset(dialog)


def create_dataset_generator_page():
    """Create the dataset generator page."""
    # Require authentication
    if not auth_manager.require_auth():
        return

    page = DatasetGeneratorWizard()
    page.build_ui()
    return page
