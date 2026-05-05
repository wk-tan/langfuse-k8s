"""
Dataset Validation Handler for Dataset Generator wizard.

Handles validation logic including:
- Running completeness validation checks
- Displaying validation results
- Managing validation state
"""

import asyncio

from langfuse_k8s.playground.core.services.dataset_generator_service import (
    dataset_generator_service,
)
from nicegui import ui


class DatasetValidationHandler:
    """Handles validation logic for dataset generator."""

    def __init__(self, wizard):
        """Initialize with reference to parent wizard."""
        self.wizard = wizard

    def run_validation(self):
        """Run validation check using the service."""
        if (
            not self.wizard.selected_project
            or not self.wizard.selected_prompts
            or not self.wizard.selected_dataset
        ):
            ui.notify(
                "Please complete all selections before validation", type="warning"
            )
            return

        # Disable validation button to prevent spam clicks
        if self.wizard.validation_button:
            self.wizard.validation_button.props("disable")

        # Clear existing validation results to avoid confusion
        if self.wizard.validation_container:
            self.wizard.validation_container.clear()
            with self.wizard.validation_container:
                ui.markdown("🔄 Running validation...").classes("text-blue-600")

        # Clear validation results
        self.wizard.validation_results = {}

        # Get dataset size for notification message
        dataset_info = dataset_generator_service.get_dataset_info(
            self.wizard.selected_project, self.wizard.selected_dataset
        )
        item_count = dataset_info.get("item_count", 0)

        # Show notification immediately and store reference to dismiss it later
        if item_count > 500:
            self.wizard._validation_notification = ui.notification(
                f"Validating large dataset ({item_count} items)... This may take a few minutes.",
                type="ongoing",
                timeout=None,
            )
        else:
            self.wizard._validation_notification = ui.notification(
                "Running validation check...", type="ongoing", timeout=None
            )

        # Use ui.timer (not asyncio.create_task) so the callback inherits
        # the NiceGUI slot stack — ui.notify/ui.notification inside the
        # handler need that context. Async callback + asyncio.to_thread
        # below keeps the event loop responsive without blocking heartbeats.
        ui.timer(0.0, self._execute_validation_async, once=True)

    async def _execute_validation_async(self):
        """Execute validation without blocking the asyncio event loop."""
        try:
            self.wizard.validation_results = await asyncio.to_thread(
                dataset_generator_service.validate_prompt_completeness,
                self.wizard.selected_project,
                self.wizard.selected_prompts,
                self.wizard.selected_dataset,
                self.wizard.selected_prompt_versions,
                self.wizard.selected_dataset_runs,
            )

            # Dismiss the running notification
            if self.wizard._validation_notification:
                self.wizard._validation_notification.dismiss()

            # Re-enable validation button
            if self.wizard.validation_button:
                self.wizard.validation_button.props("disable=false")

            if "error" in self.wizard.validation_results:
                ui.notify(
                    f"Validation error: {self.wizard.validation_results['error']}",
                    type="negative",
                )
            else:
                ui.notify("Validation completed!", type="positive")

        except Exception as e:
            # Dismiss the running notification on error
            if self.wizard._validation_notification:
                self.wizard._validation_notification.dismiss()

            # Re-enable validation button
            if self.wizard.validation_button:
                self.wizard.validation_button.props("disable=false")

            ui.notify(f"Validation failed: {str(e)}", type="negative")
            self.wizard.validation_results = {"error": str(e)}

        self.show_validation_results()
        self.wizard.update_navigation_buttons()

    def show_validation_results(self):
        """Show validation results."""
        self.wizard.validation_container.clear()  # pyright: ignore

        with self.wizard.validation_container:  # pyright: ignore
            if "error" in self.wizard.validation_results:
                ui.markdown(
                    f"**Error:** {self.wizard.validation_results['error']}"
                ).classes("text-red-600 mb-3")
                return

            results = self.wizard.validation_results.get("results", {})
            overall_complete = self.wizard.validation_results.get(
                "overall_complete", False
            )

            ui.markdown("**Validation Status:**").classes("mb-3")

            # Show results for each prompt
            for prompt_name, prompt_result in results.items():
                complete_count = prompt_result.get("complete_count", 0)
                total_count = prompt_result.get("total_count", 0)

                with ui.row().classes("items-center gap-3 p-2"):
                    if complete_count == total_count:
                        ui.icon("check_circle", color="green").classes("text-xl")
                        ui.label(
                            f"{prompt_name}: {complete_count}/{total_count} complete"
                        ).classes("text-green-700")
                    else:
                        ui.icon("error", color="red").classes("text-xl")
                        missing_count = total_count - complete_count
                        ui.label(
                            f"{prompt_name}: {complete_count}/{total_count} (missing {missing_count})"
                        ).classes("text-red-700")

            # Overall status
            if not overall_complete:
                with ui.card().classes(
                    "w-full p-4 bg-red-50 border border-red-200 mt-4"
                ):
                    ui.markdown("❌ **Cannot generate dataset**").classes(
                        "text-red-700 font-bold"
                    )
                    ui.markdown(
                        "Some prompts are missing outputs. Please run the missing prompts first."
                    ).classes("text-red-600")
            else:
                with ui.card().classes(
                    "w-full p-4 bg-green-50 border border-green-200 mt-4"
                ):
                    ui.markdown("✅ **All prompts complete!**").classes(
                        "text-green-700 font-bold"
                    )
                    ui.markdown("Ready to proceed with dataset generation.").classes(
                        "text-green-600"
                    )
