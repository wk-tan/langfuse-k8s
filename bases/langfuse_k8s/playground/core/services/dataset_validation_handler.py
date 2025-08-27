"""
Dataset Validation Handler for Dataset Generator wizard.

Handles validation logic including:
- Running completeness validation checks
- Displaying validation results
- Managing validation state
"""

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

        # Get dataset size for progress calculation
        try:
            dataset_info = dataset_generator_service.get_dataset_info(
                self.wizard.selected_project, self.wizard.selected_dataset
            )
            item_count = dataset_info.get("item_count", 0)

            if item_count > 500:
                ui.notify(
                    f"Validating large dataset ({item_count} items)... This may take a few minutes.",
                    timeout=60,
                )
            else:
                ui.notify("Running validation check...", timeout=30)

            self.wizard.validation_results = (
                dataset_generator_service.validate_prompt_completeness(
                    self.wizard.selected_project,
                    self.wizard.selected_prompts,
                    self.wizard.selected_dataset,
                    self.wizard.selected_prompt_versions,
                    self.wizard.selected_dataset_runs,
                )
            )

            if "error" in self.wizard.validation_results:
                ui.notify(
                    f"Validation error: {self.wizard.validation_results['error']}",
                    type="negative",
                )
            else:
                ui.notify("Validation completed!", type="positive")

        except Exception as e:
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
