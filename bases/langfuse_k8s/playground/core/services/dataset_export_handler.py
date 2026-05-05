"""
Dataset Export Handler for Dataset Generator wizard.

Handles final dataset generation and export including:
- Preview data generation
- Final dataset preparation with original variables
- Dataset export to Langfuse
- Conflict resolution dialogs
"""

import asyncio

from langfuse_k8s.playground.core.services.dataset_generator_service import (
    dataset_generator_service,
)
from nicegui import ui


class DatasetExportHandler:
    """Handles dataset export and generation for dataset generator."""

    def __init__(self, wizard):
        """Initialize with reference to parent wizard."""
        self.wizard = wizard

    def generate_preview_data(self):
        """Generate preview data by collecting outputs from selected prompts."""
        if (
            not self.wizard.selected_project
            or not self.wizard.selected_prompts
            or not self.wizard.selected_dataset
        ):
            return

        try:
            # Use the service to collect outputs
            collected_result = dataset_generator_service.collect_prompt_outputs(
                self.wizard.selected_project,
                self.wizard.selected_prompts,
                self.wizard.selected_dataset,
                self.wizard.variable_mappings,
                self.wizard.selected_prompt_versions,
                self.wizard.selected_original_variables,  # Include selected original variables
                self.wizard.selected_dataset_runs,  # Include selected dataset runs
                self.wizard.group_variables_enabled,  # Pass grouping flag
                self.wizard.group_variable_name,  # Pass group name
            )

            if "error" in collected_result:
                ui.notify(
                    f"Error generating preview: {collected_result['error']}",
                    type="negative",
                )
                self.wizard.generated_data = []
            else:
                self.wizard.generated_data = collected_result.get("collected_data", [])

        except Exception as e:
            ui.notify(f"Error generating preview: {str(e)}", type="negative")
            self.wizard.generated_data = []

    def prepare_final_dataset_data(self):
        """Merge generated data with selected original variables."""
        if (
            not self.wizard.generated_data
            or not self.wizard.selected_original_variables
        ):
            return self.wizard.generated_data

        # Check if required data is available
        if not self.wizard.selected_project or not self.wizard.selected_dataset:
            return self.wizard.generated_data

        # Get dataset info to access original items (cached)
        dataset_info = self.wizard.selection_handler.get_cached_dataset_info(
            self.wizard.selected_dataset
        )

        if "error" in dataset_info:
            return self.wizard.generated_data

        # Create lookup map of item_id -> original input data
        original_data_map = {}
        for item in dataset_info.get("items", []):
            if hasattr(item, "input") and isinstance(item.input, dict):
                original_data_map[item.id] = item.input

        # Merge original variables with generated data
        enriched_data = []
        for item_data in self.wizard.generated_data:
            item_id = item_data.get("item_id")

            # Start with the generated data
            enriched_item = item_data.copy()

            # Add selected original variables if available
            if item_id in original_data_map:
                original_input = original_data_map[item_id]
                for var_name in self.wizard.selected_original_variables:
                    if var_name in original_input:
                        enriched_item[var_name] = original_input[var_name]

            enriched_data.append(enriched_item)

        return enriched_data

    def generate_and_save_dataset(self):
        """Generate and save dataset to Langfuse with error handling."""
        # Quick validation before disabling button
        if not self.wizard.new_dataset_name.strip():
            ui.notify("Please enter a dataset name", type="warning")
            return

        if not self.wizard.generated_data:
            ui.notify(
                "No data to save. Please generate preview data first.", type="warning"
            )
            return

        # Check if dataset already exists before proceeding
        if (
            self.wizard.selected_project
            and dataset_generator_service.check_dataset_exists(
                self.wizard.selected_project, self.wizard.new_dataset_name
            )
        ):
            self.show_dataset_exists_dialog()
            return

        # Disable button immediately
        if self.wizard.generate_button:
            self.wizard.generate_button.props("disable")

        # Show ongoing notification
        self.wizard._dataset_generation_notification = ui.notification(
            "Saving dataset to Langfuse... Please wait.",
            type="ongoing",
            timeout=None,
        )

        # ui.timer awaits async callbacks AND sets up the NiceGUI slot
        # stack so ui.notify inside the handler works. asyncio.to_thread
        # below offloads the blocking N×create_dataset_item HTTP loop.
        ui.timer(0.0, self._execute_generation_async, once=True)

    async def _execute_generation_async(self):
        """Execute the actual dataset generation off the event loop."""
        try:
            # Ensure we have a valid project
            if not self.wizard.selected_project:
                ui.notify("No project selected", type="warning")
                if self.wizard._dataset_generation_notification:
                    self.wizard._dataset_generation_notification.dismiss()
                # Re-enable button
                if self.wizard.generate_button:
                    self.wizard.generate_button.props("disable=false")
                return

            # Prepare final dataset data by merging generated data with selected original variables
            final_dataset_data = self.prepare_final_dataset_data()

            # Use the enriched dataset data
            result = await asyncio.to_thread(
                dataset_generator_service.generate_new_dataset,
                self.wizard.selected_project,
                self.wizard.new_dataset_name,
                self.wizard.new_dataset_description,
                final_dataset_data,
            )

            # Dismiss ongoing notification
            if self.wizard._dataset_generation_notification:
                self.wizard._dataset_generation_notification.dismiss()

            if result.get("success"):
                ui.notify(
                    f"✅ Dataset '{self.wizard.new_dataset_name}' saved successfully!",
                    type="positive",
                )
                # Re-enable button after successful completion
                if self.wizard.generate_button:
                    self.wizard.generate_button.props("disable=false")
                # Clear wizard state after successful completion
                self.wizard.clear_wizard_state()
            else:
                error_msg = result.get("error", "Unknown error")
                ui.notify(f"❌ Failed to save dataset: {error_msg}", type="negative")
                # Re-enable button on error
                if self.wizard.generate_button:
                    self.wizard.generate_button.props("disable=false")

        except Exception as e:
            # Dismiss ongoing notification on error
            if self.wizard._dataset_generation_notification:
                self.wizard._dataset_generation_notification.dismiss()
            ui.notify(f"❌ Error saving dataset: {str(e)}", type="negative")
            # Re-enable button on error
            if self.wizard.generate_button:
                self.wizard.generate_button.props("disable=false")

    def show_dataset_exists_dialog(self):
        """Show dialog for handling existing dataset name."""
        with ui.dialog() as exists_dialog:
            with ui.card().style("min-width: 400px;"):
                ui.markdown("## ⚠️ Dataset Already Exists").classes("mb-4")
                ui.markdown(
                    f"A dataset named **'{self.wizard.new_dataset_name}'** already exists in Langfuse."
                ).classes("mb-4")
                ui.markdown("What would you like to do?").classes("mb-4")

                with ui.column().classes("w-full gap-3"):
                    ui.button(
                        "🔄 Replace Existing Dataset",
                        on_click=lambda: self.proceed_with_replacement(exists_dialog),
                    ).classes(
                        "w-full bg-orange-500 hover:bg-orange-600 text-white py-3"
                    )

                    ui.button(
                        "📝 Choose Different Name",
                        on_click=lambda: self.choose_different_name(exists_dialog),
                    ).classes("w-full bg-blue-500 hover:bg-blue-600 text-white py-3")

                    ui.button("❌ Cancel", on_click=exists_dialog.close).classes(
                        "w-full bg-gray-500 hover:bg-gray-600 text-white py-2"
                    )

        exists_dialog.open()

    def proceed_with_replacement(self, dialog):
        """Proceed with replacing the existing dataset."""
        dialog.close()

        # Disable button
        if self.wizard.generate_button:
            self.wizard.generate_button.props("disable")

        # Show ongoing notification
        self.wizard._dataset_generation_notification = ui.notification(
            "Replacing existing dataset... Please wait.",
            type="ongoing",
            timeout=None,
        )

        # ui.timer awaits async callbacks AND sets up the NiceGUI slot
        # stack so ui.notify inside the handler works. asyncio.to_thread
        # below offloads the blocking N×create_dataset_item HTTP loop.
        ui.timer(0.0, self._execute_replacement_async, once=True)

    async def _execute_replacement_async(self):
        """Execute the actual dataset replacement off the event loop."""
        try:
            # Ensure we have a valid project
            if not self.wizard.selected_project:
                ui.notify("No project selected", type="warning")
                if self.wizard._dataset_generation_notification:
                    self.wizard._dataset_generation_notification.dismiss()
                # Re-enable button
                if self.wizard.generate_button:
                    self.wizard.generate_button.props("disable=false")
                return

            # Prepare final dataset data by merging generated data with selected original variables
            final_dataset_data = self.prepare_final_dataset_data()

            # Generate dataset (create_dataset_item with id will automatically update/replace)
            result = await asyncio.to_thread(
                dataset_generator_service.generate_new_dataset,
                self.wizard.selected_project,
                self.wizard.new_dataset_name,
                self.wizard.new_dataset_description,
                final_dataset_data,
            )

            # Dismiss ongoing notification
            if self.wizard._dataset_generation_notification:
                self.wizard._dataset_generation_notification.dismiss()

            if result.get("success"):
                ui.notify(
                    f"✅ Dataset '{self.wizard.new_dataset_name}' replaced successfully!",
                    type="positive",
                )
                # Re-enable button after successful completion
                if self.wizard.generate_button:
                    self.wizard.generate_button.props("disable=false")
                # Clear wizard state after successful completion
                self.wizard.clear_wizard_state()
            else:
                error_msg = result.get("error", "Unknown error")
                ui.notify(f"❌ Failed to replace dataset: {error_msg}", type="negative")
                # Re-enable button on error
                if self.wizard.generate_button:
                    self.wizard.generate_button.props("disable=false")

        except Exception as e:
            # Dismiss ongoing notification on error
            if self.wizard._dataset_generation_notification:
                self.wizard._dataset_generation_notification.dismiss()
            ui.notify(f"❌ Error replacing dataset: {str(e)}", type="negative")
            # Re-enable button on error
            if self.wizard.generate_button:
                self.wizard.generate_button.props("disable=false")

    def choose_different_name(self, dialog):
        """Let user choose a different name."""
        dialog.close()

        with ui.dialog() as name_dialog:
            with ui.card().style("min-width: 400px;"):
                ui.markdown("## 📝 Choose New Name").classes("mb-4")

                new_name_input = ui.input(
                    label="New Dataset Name",
                    value=f"{self.wizard.new_dataset_name}_v2",
                    placeholder="Enter new dataset name",
                ).classes("w-full")

                with ui.row().classes("w-full justify-end gap-2 mt-4"):
                    ui.button("Cancel", on_click=name_dialog.close).classes(
                        "bg-gray-500 text-white"
                    )

                    def save_with_new_name():
                        new_name = new_name_input.value.strip()
                        if new_name:
                            self.wizard.new_dataset_name = new_name
                            name_dialog.close()
                            self.generate_and_save_dataset()  # Retry with new name
                        else:
                            ui.notify("Please enter a valid name", type="warning")

                    ui.button("Save", on_click=save_with_new_name).classes(
                        "bg-green-500 text-white"
                    )

        name_dialog.open()

    def replace_existing_dataset(self, dialog):
        """Replace the existing dataset (deprecated - kept for compatibility)."""
        dialog.close()
        ui.notify("Replacing existing dataset...", timeout=30)

        try:
            result = {
                "success": True,
                "dataset_id": "replaced_dataset_id_123",
            }  # Mock result

            if result.get("success"):
                ui.notify(
                    f"✅ Dataset '{self.wizard.new_dataset_name}' replaced successfully!",
                    type="positive",
                )
                # Clear wizard state after successful completion
                self.wizard.clear_wizard_state()
            else:
                ui.notify(
                    f"❌ Failed to replace dataset: {result.get('error')}",
                    type="negative",
                )
        except Exception as e:
            ui.notify(f"❌ Error replacing dataset: {str(e)}", type="negative")
