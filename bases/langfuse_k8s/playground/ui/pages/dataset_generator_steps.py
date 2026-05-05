"""
Step classes for the Dataset Generator wizard.

Each step is responsible for its own UI creation and validation logic.
"""

import asyncio

from langfuse_k8s.playground.core.services.dataset_generator_service import (
    dataset_generator_service,
)
from langfuse_k8s.playground.core.services.global_state import global_state
from nicegui import ui


class BaseStep:
    """Base class for all wizard steps."""

    def __init__(self, wizard):
        self.wizard = wizard

    def create_ui(self):
        """Create the UI for this step. Must be implemented by subclasses."""
        raise NotImplementedError

    def can_proceed(self) -> bool:
        """Check if user can proceed from this step. Must be implemented by subclasses."""
        raise NotImplementedError


class PromptSelectionStep(BaseStep):
    """Step 1: Prompt Selection Interface."""

    def create_ui(self):
        with ui.column().classes("w-full gap-6"):
            # Header
            ui.markdown("## 🎯 Select Source Prompts").classes("text-blue-700 mb-4")
            ui.markdown(
                "Choose which prompts to use as sources for generating the new dataset. "
                "The system will collect outputs from these prompts for each dataset item."
            ).classes("text-gray-600 mb-6")

            # Load prompt versions for current project
            current_project = global_state.get_current_project()
            if current_project:
                # Load prompt versions when we show this step
                self.wizard.prompt_handler.load_prompt_versions_for_project(
                    current_project
                )

            # Prompt selection grid
            with ui.card().classes("w-full p-6"):
                ui.markdown("### Available Prompts").classes("mb-4")
                self.wizard.prompt_selection_container = ui.column().classes(
                    "w-full gap-3"
                )
                self.wizard.prompt_handler.rebuild_prompt_selection()

    def can_proceed(self) -> bool:
        return (
            global_state.get_current_project() is not None
            and len(self.wizard.selected_prompts) > 0
        )


class DatasetSelectionStep(BaseStep):
    """Step 2: Dataset Selection Interface."""

    def create_ui(self):
        with ui.column().classes("w-full gap-6"):
            # Header
            ui.markdown("## 📊 Choose Target Dataset").classes("text-blue-700 mb-4")
            ui.markdown(
                "Select the dataset that contains the items for which you want to generate outputs. "
                "The system will check if all selected prompts have been run on all items in this dataset."
            ).classes("text-gray-600 mb-6")

            # Dataset selection
            with ui.card().classes("w-full p-6"):
                ui.markdown("### Available Datasets").classes("mb-4")

                self.wizard.dataset_select = ui.select(
                    self.wizard.available_datasets,
                    label="Choose Dataset",
                    value=self.wizard.selected_dataset,
                ).classes("w-full")

                def on_dataset_change(e):
                    self.wizard.selected_dataset = e.value
                    if e.value:
                        self.wizard.show_dataset_info(e.value)
                        # Show dataset runs selection for selected prompts
                        self.wizard.show_dataset_runs_selection()
                    self.wizard.update_navigation_buttons()

                self.wizard.dataset_select.on_value_change(on_dataset_change)

                # Dataset info panel
                self.wizard.dataset_info_container = ui.column().classes("w-full mt-4")
                if self.wizard.selected_dataset:
                    self.wizard.show_dataset_info(self.wizard.selected_dataset)

                # Dataset runs selection panel
                self.wizard.dataset_runs_container = ui.column().classes("w-full mt-4")
                if self.wizard.selected_dataset and self.wizard.selected_prompts:
                    self.wizard.show_dataset_runs_selection()

    def can_proceed(self) -> bool:
        # Check if dataset is selected
        if not self.wizard.selected_dataset:
            return False

        # STRICT VALIDATION: ALL selected prompts must have matching dataset runs
        # If any prompt doesn't have a matching dataset run, block progression
        for prompt_name in self.wizard.selected_prompts:
            # Check if this prompt has available runs
            if prompt_name not in self.wizard.available_dataset_runs:
                return False

            # Check if this prompt has a selected run
            if prompt_name not in self.wizard.selected_dataset_runs:
                return False

            # Check if the available runs list is not empty
            if not self.wizard.available_dataset_runs[prompt_name]:
                return False

        return True


class ValidationStep(BaseStep):
    """Step 3: Data Validation Interface."""

    def create_ui(self):
        with ui.column().classes("w-full gap-6"):
            # Header
            ui.markdown("## ✅ Completeness Validation").classes("text-blue-700 mb-4")
            ui.markdown(
                "Checking if all selected prompts have outputs for all items in the chosen dataset. "
                "This ensures we can generate a complete dataset."
            ).classes("text-gray-600 mb-6")

            # Validation results
            with ui.card().classes("w-full p-6"):
                ui.markdown("### Validation Results").classes("mb-4")

                # Validation status
                with ui.column().classes("w-full gap-3"):
                    self.wizard.validation_button = ui.button(
                        "🔄 Run Validation Check", on_click=self.wizard.run_validation
                    ).classes(
                        "w-full bg-blue-500 hover:bg-blue-600 text-white py-3 rounded"
                    )

                    # Results container
                    self.wizard.validation_container = ui.column().classes(
                        "w-full mt-4"
                    )

                    # Show existing results if available
                    if self.wizard.validation_results:
                        self.wizard.show_validation_results()

    def can_proceed(self) -> bool:
        return bool(
            self.wizard.validation_results
        ) and self.wizard.validation_results.get("overall_complete", False)


class VariableMappingStep(BaseStep):
    """Step 4: Variable Mapping Interface."""

    def create_ui(self):
        with ui.column().classes("w-full gap-6"):
            # Header
            ui.markdown("## 🏷️ Map Outputs to Variables").classes("text-blue-700 mb-4")
            ui.markdown(
                "Define variable names for each prompt output. These will be the column names "
                "in your generated dataset."
            ).classes("text-gray-600 mb-6")

            # Variable mapping
            with ui.card().classes("w-full p-6"):
                ui.markdown("### Variable Mapping").classes("mb-4")

                with ui.column().classes("w-full gap-4"):
                    # Reset button and grouping options
                    with ui.row().classes("gap-2 mb-4 items-center"):
                        ui.button(
                            "🔄 Reset", on_click=self.wizard.reset_variable_names
                        ).classes(
                            "bg-gray-500 hover:bg-gray-600 text-white px-4 py-2 rounded"
                        )

                        # Grouping toggle
                        self.wizard.group_checkbox = ui.checkbox(
                            "Group variables together",
                            value=self.wizard.group_variables_enabled,
                        ).classes("ml-4")

                        def on_group_toggle(e):
                            self.wizard.group_variables_enabled = e.value
                            if self.wizard.group_name_input:
                                self.wizard.group_name_input.set_visibility(e.value)

                        self.wizard.group_checkbox.on_value_change(on_group_toggle)

                    # Group name input (shown only when grouping is enabled)
                    with ui.row().classes(
                        "w-full items-center gap-4 p-3 border rounded bg-blue-50"
                    ):
                        ui.label("Group Name →").classes("w-48 font-medium")
                        self.wizard.group_name_input = ui.input(
                            label="Group Variable Name",
                            value=self.wizard.group_variable_name,
                            placeholder="e.g., insights",
                        ).classes("flex-1")
                        self.wizard.group_name_input.set_visibility(
                            self.wizard.group_variables_enabled
                        )

                        def on_group_name_change(e):
                            self.wizard.group_variable_name = e.value

                        self.wizard.group_name_input.on_value_change(
                            on_group_name_change
                        )

                    ui.markdown("**Prompt Output Variables:**").classes("mt-4")

                    # Mapping inputs - no validation on change, only on Next button click
                    self.wizard.mapping_inputs = {}
                    for prompt in self.wizard.selected_prompts:
                        display_name = prompt.replace("_", " ").title()
                        current_mapping = self.wizard.variable_mappings.get(prompt, "")

                        with ui.row().classes("items-center gap-4 p-3 border rounded"):
                            ui.label(f"{display_name} →").classes("w-48 font-medium")
                            variable_input = ui.input(
                                label="Variable Name",
                                value=current_mapping,
                                placeholder="e.g., work_styles",
                            ).classes("flex-1")

                            # Store input reference for validation later
                            self.wizard.mapping_inputs[prompt] = variable_input

    def can_proceed(self) -> bool:
        # Always allow Next button to be clicked - validation happens in wizard.go_next_step
        return True


class DatasetGenerationStep(BaseStep):
    """Step 5: Dataset Generation Interface."""

    def create_ui(self):
        with ui.column().classes("w-full gap-6"):
            # Header
            ui.markdown("## 🚀 Generate New Dataset").classes("text-blue-700 mb-4")
            ui.markdown(
                "Review your configuration and generate the new dataset. "
                "The dataset will be saved directly to Langfuse."
            ).classes("text-gray-600 mb-6")

            # Generation configuration
            with ui.card().classes("w-full p-6"):
                ui.markdown("### Dataset Configuration").classes("mb-4")

                with ui.column().classes("w-full gap-4"):
                    # Dataset name and description
                    dataset_name_input = ui.input(
                        label="New Dataset Name",
                        value=self.wizard.new_dataset_name,
                        placeholder="Enter dataset name",
                    ).classes("w-full")

                    def on_name_change(e):
                        self.wizard.new_dataset_name = e.value

                    dataset_name_input.on_value_change(on_name_change)

                    dataset_desc_input = (
                        ui.textarea(
                            label="Description",
                            value=self.wizard.new_dataset_description,
                            placeholder="Enter dataset description",
                        )
                        .classes("w-full")
                        .style("height: 80px;")
                    )  # Reduced height

                    def on_desc_change(e):
                        self.wizard.new_dataset_description = e.value

                    dataset_desc_input.on_value_change(on_desc_change)

            # Original dataset variables selection
            with ui.card().classes("w-full p-6"):
                ui.markdown("### Include Original Variables").classes("mb-4")
                ui.markdown(
                    "Select which variables from the original dataset items to include in the new dataset."
                ).classes("text-gray-600 mb-4")

                # Container for original variables selection
                self.wizard.original_variables_container = ui.column().classes(
                    "w-full gap-2"
                )

                # Load and show available original variables
                self._load_original_variables()
                self._create_original_variables_selection()

            # Preview section with manual generation
            with ui.card().classes("w-full p-6"):
                ui.markdown("### Dataset Preview").classes("mb-4")

                # Container for preview content
                self.wizard.preview_container = ui.column().classes("w-full")

                # Show preview if already generated, otherwise show button
                if not self.wizard.generated_data:
                    with self.wizard.preview_container:
                        ui.markdown(
                            "Click the button below to generate a preview of the cross-join dataset."
                        ).classes("text-gray-600 mb-4")

                        self.wizard.preview_button = ui.button(
                            "🔄 Generate Preview",
                            on_click=self._trigger_preview_generation,
                        ).classes(
                            "bg-blue-500 hover:bg-blue-600 text-white px-6 py-3 rounded"
                        )
                else:
                    # Data already generated, show it
                    self._show_preview_content()

            # Single generation button with reduced spacing
            with ui.row().classes("w-full justify-center mt-4"):
                self.wizard.generate_button = ui.button(
                    "🚀 Generate Dataset on Langfuse",
                    on_click=self.wizard.generate_and_save_dataset,
                ).classes(
                    "bg-green-500 hover:bg-green-600 text-white px-8 py-4 rounded-lg font-semibold text-lg"
                )

    def _trigger_preview_generation(self):
        """Trigger preview generation with UI feedback (non-blocking pattern)."""
        # Disable the preview button immediately
        if hasattr(self.wizard, "preview_button") and self.wizard.preview_button:
            self.wizard.preview_button.props("disable")

        # Show ongoing notification
        self.wizard._generation_notification = ui.notification(
            "Generating cross-join preview... This may take a while for large datasets.",
            type="ongoing",
            timeout=None,
        )

        # ui.timer awaits async callbacks AND sets up the NiceGUI slot
        # stack so ui.notify inside the handler works. asyncio.to_thread
        # below offloads the blocking I/O (paginated trace.list etc.).
        ui.timer(0.0, self._execute_preview_generation, once=True)

    async def _execute_preview_generation(self):
        """Execute the actual preview generation off the event loop."""
        try:
            await asyncio.to_thread(self.wizard.generate_preview_data)

            # Dismiss notification
            if self.wizard._generation_notification:
                self.wizard._generation_notification.dismiss()

            # Clear button and show preview
            if self.wizard.preview_container:
                self.wizard.preview_container.clear()
                with self.wizard.preview_container:
                    self._show_preview_content()

            ui.notify("✅ Preview generated successfully!", type="positive")

        except Exception as e:
            # Dismiss notification on error
            if self.wizard._generation_notification:
                self.wizard._generation_notification.dismiss()

            ui.notify(f"❌ Error generating preview: {str(e)}", type="negative")

            if self.wizard.preview_container:
                self.wizard.preview_container.clear()
                with self.wizard.preview_container:
                    ui.markdown(f"**Error:** {str(e)}").classes("text-red-600 mb-4")
                    # Re-show the button to allow retry
                    ui.button(
                        "🔄 Retry Preview Generation",
                        on_click=self._trigger_preview_generation,
                    ).classes(
                        "bg-blue-500 hover:bg-blue-600 text-white px-6 py-3 rounded"
                    )

    def _show_preview_content(self):
        """Show the preview content (summary and expandable preview)."""
        # Show summary
        ui.markdown(f"**Total Items:** {len(self.wizard.generated_data)}").classes(
            "mb-4"
        )

        # Build variables list (handle grouping)
        if self.wizard.group_variables_enabled and self.wizard.group_variable_name:
            variables_display = f"{self.wizard.group_variable_name}: {{{', '.join(self.wizard.variable_mappings.values())}}}"
        else:
            variables_display = ", ".join(self.wizard.variable_mappings.values())

        ui.markdown(f"**Variables:** {variables_display}").classes("mb-4 text-blue-600")

        # Expandable preview with delete functionality
        self.wizard.create_expandable_preview()

    def _load_original_variables(self):
        """Load available variables from the original dataset items."""
        if not self.wizard.selected_dataset:
            return

        # Get the first dataset item to extract available variables
        dataset_info = dataset_generator_service.get_dataset_info(
            self.wizard.selected_project, self.wizard.selected_dataset
        )

        if "error" not in dataset_info and dataset_info.get("items"):
            first_item = dataset_info["items"][0]
            if hasattr(first_item, "input") and isinstance(first_item.input, dict):
                # Extract all keys from the first item's input as available variables
                self.wizard.available_original_variables = set(first_item.input.keys())
            else:
                self.wizard.available_original_variables = set()
        else:
            self.wizard.available_original_variables = set()

    def _create_original_variables_selection(self):
        """Create checkbox selection UI for original variables."""
        with self.wizard.original_variables_container:
            if not self.wizard.available_original_variables:
                ui.label("No original variables found in the dataset.").classes(
                    "text-gray-500 italic"
                )
                return

            ui.label("Available variables from original dataset:").classes(
                "font-medium mb-2"
            )

            # Create checkboxes for each available variable
            self.wizard.original_variable_checkboxes = {}

            def set_all(selected: bool):
                if selected:
                    self.wizard.selected_original_variables = set(
                        self.wizard.available_original_variables
                    )
                else:
                    self.wizard.selected_original_variables = set()
                for cb in self.wizard.original_variable_checkboxes.values():
                    cb.value = selected

            with ui.row().classes("items-center gap-2 mb-2"):
                ui.button("Select All", on_click=lambda: set_all(True)).props(
                    "flat dense"
                ).classes("bg-blue-500 hover:bg-blue-600 text-white rounded")
                ui.button("Clear All", on_click=lambda: set_all(False)).props(
                    "flat dense"
                ).classes("bg-gray-400 hover:bg-gray-500 text-white rounded")

            for variable in sorted(self.wizard.available_original_variables):
                with ui.row().classes("items-center gap-2"):
                    checkbox = ui.checkbox(
                        text=variable,
                        value=variable in self.wizard.selected_original_variables,
                    )

                    def create_checkbox_handler(var_name):
                        def on_checkbox_change(e):
                            if e.value:
                                self.wizard.selected_original_variables.add(var_name)
                            else:
                                self.wizard.selected_original_variables.discard(
                                    var_name
                                )

                        return on_checkbox_change

                    checkbox.on_value_change(create_checkbox_handler(variable))
                    self.wizard.original_variable_checkboxes[variable] = checkbox

    def can_proceed(self) -> bool:
        return True  # Last step
