"""
Dataset Prompt Handler for Dataset Generator wizard.

Handles all prompt-related business logic including:
- Loading prompt versions from Langfuse
- Managing prompt selection UI
- Validating prompt versions
- Handling prompt selection state
"""

from langfuse_k8s.langfuse.core import get_prompt_by_version
from langfuse_k8s.playground.core.services.project_service import (
    get_langfuse_client_for_project,
    load_prompts_for_project,
)
from nicegui import ui


class DatasetPromptHandler:
    """Handles prompt selection and validation for dataset generator."""

    def __init__(self, wizard):
        """Initialize with reference to parent wizard."""
        self.wizard = wizard

    def load_prompt_versions_for_project(self, project_name: str):
        """Load prompt versions from Langfuse for the selected project."""
        try:
            # Load prompts on-demand
            self.wizard.available_prompts = load_prompts_for_project(project_name)

            # Load versions for each prompt
            langfuse_client = get_langfuse_client_for_project(project_name)

            self.wizard.available_prompt_versions = {}
            self.wizard.selected_prompt_versions = {}

            for prompt_name in self.wizard.available_prompts.keys():
                try:
                    # Get latest version first
                    latest_prompt = langfuse_client.get_prompt(  # pyright: ignore
                        prompt_name, label="latest", cache_ttl_seconds=0
                    )
                    latest_version = latest_prompt.version

                    # Generate version list in reverse order (latest first)
                    versions = [str(v) for v in range(latest_version, 0, -1)]
                    self.wizard.available_prompt_versions[prompt_name] = versions
                    self.wizard.selected_prompt_versions[prompt_name] = str(
                        latest_version
                    )

                except Exception as e:
                    # Fallback if version loading fails
                    print(
                        f"Warning: Could not load versions for prompt '{prompt_name}': {e}"
                    )
                    self.wizard.available_prompt_versions[prompt_name] = ["1"]
                    self.wizard.selected_prompt_versions[prompt_name] = "1"

            ui.notify(
                f"Loaded versions for {len(self.wizard.available_prompts)} prompts",
                type="positive",
            )
        except Exception as e:
            ui.notify(f"Error loading prompt versions: {str(e)}", type="negative")
            self.wizard.available_prompt_versions = {}
            self.wizard.selected_prompt_versions = {}

    def rebuild_prompt_selection(self):
        """Rebuild the prompt selection UI."""
        if not self.wizard.prompt_selection_container:
            return

        try:
            self.wizard.prompt_selection_container.clear()

            with self.wizard.prompt_selection_container:
                if not self.wizard.available_prompts:
                    ui.markdown("*Select a project to see available prompts*").classes(
                        "text-gray-400 italic p-4"
                    )
                    return

                # Select all/clear all buttons
                with ui.row().classes("gap-2 mb-4"):
                    ui.button("Select All", on_click=self.select_all_prompts).classes(
                        "bg-blue-500 hover:bg-blue-600 text-white px-4 py-2 rounded"
                    )
                    ui.button("Clear All", on_click=self.clear_all_prompts).classes(
                        "bg-gray-500 hover:bg-gray-600 text-white px-4 py-2 rounded"
                    )
                    ui.label(f"{len(self.wizard.selected_prompts)} selected").classes(
                        "text-sm text-gray-600 mt-2"
                    )

                # Prompt checkboxes with version selection
                for prompt_key, prompt_name in self.wizard.available_prompts.items():
                    with (
                        ui.row()
                        .classes(
                            "w-full items-center gap-3 p-3 hover:bg-blue-50 rounded border border-gray-200"
                        )
                        .style("width: 100%;")
                    ):
                        # Checkbox
                        ui.checkbox(
                            value=prompt_key in self.wizard.selected_prompts,
                            on_change=lambda e, p=prompt_key: (
                                self.toggle_prompt_selection(p, e.value)
                            ),
                        ).props('color="primary"').classes("q-checkbox flex-shrink-0")

                        ui.icon("psychology").classes("text-blue-600 flex-shrink-0")
                        with ui.column().classes("flex-1 min-w-0"):
                            ui.label(prompt_name).classes("font-medium text-sm")
                            ui.label(f"ID: {prompt_key}").classes(
                                "text-xs text-gray-500 truncate"
                            )

                        # Version selector
                        if prompt_key in self.wizard.available_prompt_versions:
                            versions = self.wizard.available_prompt_versions[prompt_key]
                            current_version = self.wizard.selected_prompt_versions.get(
                                prompt_key, versions[0] if versions else "1"
                            )

                            version_select = ui.select(
                                {v: f"v{v}" for v in versions},
                                label="Version",
                                value=current_version,
                            ).classes("w-24")

                            def create_version_handler(prompt_name):
                                def on_version_change(e):
                                    self.wizard.selected_prompt_versions[
                                        prompt_name
                                    ] = e.value
                                    self.wizard.save_wizard_state()  # Save when version changes

                                return on_version_change

                            version_select.on_value_change(
                                create_version_handler(prompt_key)
                            )
        except Exception as e:
            print(f"Error in rebuild_prompt_selection: {e}")
            # Show error message in UI
            if self.wizard.prompt_selection_container:
                with self.wizard.prompt_selection_container:
                    ui.markdown(
                        "⚠️ Error loading prompts. Please try refreshing."
                    ).classes("text-red-600 p-4")

    def toggle_prompt_selection(self, prompt: str, selected: bool):
        """Toggle prompt selection."""
        if selected:
            self.wizard.selected_prompts.add(prompt)
            # Ensure version is set for selected prompts
            if (
                prompt not in self.wizard.selected_prompt_versions
                and prompt in self.wizard.available_prompt_versions
            ):
                versions = self.wizard.available_prompt_versions[prompt]
                self.wizard.selected_prompt_versions[prompt] = (
                    versions[0] if versions else "1"
                )
        else:
            self.wizard.selected_prompts.discard(prompt)

        # Save state after prompt selection changes
        self.wizard.save_wizard_state()

        # Update the selection count and next button state
        self.rebuild_prompt_selection()

        # If we have a dataset selected and we're on step 2 or later, refresh dataset runs
        if self.wizard.selected_dataset and self.wizard.current_step >= 2:
            self.wizard.show_dataset_runs_selection()

        self.wizard.update_navigation_buttons()

    def select_all_prompts(self):
        """Select all available prompts."""
        self.wizard.selected_prompts = set(self.wizard.available_prompts.keys())
        self.wizard.save_wizard_state()  # Save after bulk selection
        self.rebuild_prompt_selection()

        # If we have a dataset selected and we're on step 2 or later, refresh dataset runs
        if self.wizard.selected_dataset and self.wizard.current_step >= 2:
            self.wizard.show_dataset_runs_selection()

        self.wizard.update_navigation_buttons()

    def clear_all_prompts(self):
        """Clear all prompt selections."""
        self.wizard.selected_prompts.clear()
        self.wizard.save_wizard_state()  # Save after clearing
        self.rebuild_prompt_selection()

        # If we have a dataset selected and we're on step 2 or later, refresh dataset runs
        if self.wizard.selected_dataset and self.wizard.current_step >= 2:
            self.wizard.show_dataset_runs_selection()

        self.wizard.update_navigation_buttons()

    def validate_selected_prompt_versions(self) -> bool:
        """Validate that all selected prompt versions still exist in Langfuse."""
        if not self.wizard.selected_project or not self.wizard.selected_prompts:
            return True  # Nothing to validate

        try:
            langfuse_client = get_langfuse_client_for_project(
                self.wizard.selected_project
            )
            if not langfuse_client:
                ui.notify("Could not connect to Langfuse", type="negative")
                return False

            missing_prompts = []

            for prompt_name in self.wizard.selected_prompts:
                version = self.wizard.selected_prompt_versions.get(prompt_name)

                # Validate the prompt version exists
                prompt = get_prompt_by_version(langfuse_client, prompt_name, version)
                if prompt is None:
                    missing_prompts.append(f"'{prompt_name}' version {version}")

            if missing_prompts:
                missing_list = ", ".join(missing_prompts)
                ui.notify(
                    f"❌ The following prompt versions no longer exist: {missing_list}. "
                    "Please select different versions.",
                    type="negative",
                    timeout=8000,
                )
                return False

            return True

        except Exception as e:
            ui.notify(f"Error validating prompt versions: {str(e)}", type="negative")
            return False

    def _is_ui_element_valid(self, element) -> bool:
        """Check if a UI element is still valid and can be safely updated."""
        try:
            return element is not None and hasattr(element, "update")
        except Exception:
            return False
