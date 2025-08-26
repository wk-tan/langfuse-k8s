"""
Dataset Selection Handler for Dataset Generator wizard.

Handles all dataset selection and dataset runs related logic including:
- Dataset info retrieval with caching
- Dataset runs loading and selection
- UI updates for dataset selection
"""

from typing import Any, Dict

from langfuse_k8s.playground.core.services.dataset_generator_service import (
    dataset_generator_service,
)
from nicegui import ui


class DatasetSelectionHandler:
    """Handles dataset selection and dataset runs for dataset generator."""

    def __init__(self, wizard):
        """Initialize with reference to parent wizard."""
        self.wizard = wizard

    def get_cached_dataset_info(self, dataset_id: str) -> Dict[str, Any]:
        """Get dataset info with caching to avoid redundant API calls."""
        if not self.wizard.selected_project:
            return {"error": "No project selected"}

        cache_key = f"{self.wizard.selected_project}:{dataset_id}"

        # Return cached data if available
        if cache_key in self.wizard.cached_dataset_info:
            return self.wizard.cached_dataset_info[cache_key]

        # Fetch and cache the data
        dataset_info = dataset_generator_service.get_dataset_info(
            self.wizard.selected_project, dataset_id
        )
        self.wizard.cached_dataset_info[cache_key] = dataset_info
        return dataset_info

    def clear_dataset_cache(self):
        """Clear the dataset info cache when project/dataset changes."""
        self.wizard.cached_dataset_info.clear()

    def show_dataset_info(self, dataset_id: str):
        """Show information about the selected dataset."""
        self.wizard.dataset_info_container.clear()  # pyright: ignore

        with self.wizard.dataset_info_container:  # pyright: ignore
            with ui.card().classes("w-full p-4 bg-green-50 border border-green-200"):
                ui.markdown("### Selected Dataset Info").classes("mb-3 text-green-700")
                ui.label(f"Dataset ID: {dataset_id}").classes("text-sm")

                dataset_description = self.wizard.available_datasets.get(
                    dataset_id, dataset_id
                )
                ui.label(f"Description: {dataset_description}").classes("text-sm")

                # Get actual item count from Langfuse (cached)
                dataset_info = self.get_cached_dataset_info(dataset_id)
                if "error" in dataset_info:
                    ui.label(f"Error: {dataset_info['error']}").classes(
                        "text-sm text-red-600"
                    )
                else:
                    item_count = dataset_info.get("item_count", "Unknown")
                    ui.label(f"Total Items: {item_count}").classes(
                        "text-sm font-medium text-green-700"
                    )

    def load_dataset_runs_for_selected_prompts(self, dataset_name: str):
        """Load available dataset runs for the selected prompts."""
        if not self.wizard.selected_project or not dataset_name:
            return

        try:
            # Get all dataset runs for this dataset
            runs_info = dataset_generator_service.get_dataset_runs(
                self.wizard.selected_project, dataset_name
            )

            if "error" in runs_info:
                print(f"Error loading dataset runs: {runs_info['error']}")
                return

            runs_by_prompt = runs_info.get("runs_by_prompt", {})

            # Clear previous data
            self.wizard.available_dataset_runs.clear()

            # For each selected prompt, find matching runs using prompt.name-prompt.version combination
            for prompt_name in self.wizard.selected_prompts:
                # Get the selected version for this prompt
                prompt_version = self.wizard.selected_prompt_versions.get(
                    prompt_name, "1"
                )

                # Create the prompt.name-prompt.version key to match runs_by_prompt
                prompt_name_version_key = f"{prompt_name}-{prompt_version}"

                matching_runs = []

                # Look for exact match with prompt.name-prompt.version
                if prompt_name_version_key in runs_by_prompt:
                    matching_runs.extend(runs_by_prompt[prompt_name_version_key])

                if matching_runs:
                    # Remove duplicates and sort
                    matching_runs = sorted(list(set(matching_runs)))
                    self.wizard.available_dataset_runs[prompt_name] = matching_runs
                    # Auto-select first run if none selected
                    if prompt_name not in self.wizard.selected_dataset_runs:
                        self.wizard.selected_dataset_runs[prompt_name] = matching_runs[
                            0
                        ]

        except Exception as e:
            print(f"Error loading dataset runs: {e}")

    def show_dataset_runs_selection(self):
        """Show dataset runs selection UI for selected prompts."""
        if not hasattr(self.wizard, "dataset_runs_container"):
            return

        self.wizard.dataset_runs_container.clear()  # pyright: ignore

        if not self.wizard.selected_dataset or not self.wizard.selected_prompts:
            return

        # Load runs for current dataset
        self.load_dataset_runs_for_selected_prompts(self.wizard.selected_dataset)

        with self.wizard.dataset_runs_container:  # pyright: ignore
            if self.wizard.available_dataset_runs:
                with ui.card().classes("w-full p-4 bg-blue-50 border border-blue-200"):
                    ui.markdown("### Select Dataset Runs").classes("mb-3 text-blue-700")
                    ui.markdown(
                        "For each selected prompt, choose which dataset run to use:"
                    ).classes("text-sm text-blue-600 mb-4")

                    for prompt_name in sorted(self.wizard.selected_prompts):
                        if prompt_name in self.wizard.available_dataset_runs:
                            available_runs = self.wizard.available_dataset_runs[
                                prompt_name
                            ]
                            cached_selection = self.wizard.selected_dataset_runs.get(
                                prompt_name
                            )

                            # Validate cached selection is still available, fallback to first available
                            if cached_selection and cached_selection in available_runs:
                                current_selection = cached_selection
                            else:
                                current_selection = available_runs[0]
                                # Update the cache with valid selection
                                self.wizard.selected_dataset_runs[prompt_name] = (
                                    current_selection
                                )

                            with ui.row().classes("w-full items-center gap-4 mb-2"):
                                ui.label(f"**{prompt_name}:**").classes(
                                    "min-w-40 text-sm font-medium"
                                )

                                run_select = ui.select(
                                    {run: run for run in available_runs},
                                    label="Dataset Run",
                                    value=current_selection,
                                ).classes("flex-1")

                                def make_run_change_handler(prompt):
                                    def on_run_change(e):
                                        self.wizard.selected_dataset_runs[prompt] = (
                                            e.value
                                        )
                                        self.wizard.save_wizard_state()
                                        self.wizard.update_navigation_buttons()

                                    return on_run_change

                                run_select.on_value_change(
                                    make_run_change_handler(prompt_name)
                                )
                        else:
                            with ui.row().classes("w-full items-center gap-4 mb-2"):
                                ui.label(f"**{prompt_name}:**").classes(
                                    "min-w-40 text-sm font-medium"
                                )
                                ui.label("❌ No matching runs found").classes(
                                    "text-red-600 text-sm font-semibold"
                                )

                    # Check if any prompts are missing runs and show warning
                    missing_runs = [
                        prompt
                        for prompt in self.wizard.selected_prompts
                        if prompt not in self.wizard.available_dataset_runs
                        or not self.wizard.available_dataset_runs[prompt]
                    ]

                    if missing_runs:
                        with ui.card().classes(
                            "w-full p-4 bg-red-50 border border-red-200 mt-4"
                        ):
                            ui.markdown("### ⚠️ Action Required").classes(
                                "mb-2 text-red-700"
                            )
                            ui.markdown(
                                f"**Cannot proceed to next step.** The following prompts have no matching dataset runs: "
                                f"**{', '.join(missing_runs)}**"
                            ).classes("text-sm text-red-600 mb-2")
                            ui.markdown(
                                "Please ensure all selected prompts have been executed on this dataset, "
                                "or remove prompts that don't have matching runs."
                            ).classes("text-xs text-red-500")
            else:
                with ui.card().classes(
                    "w-full p-4 bg-orange-50 border border-orange-200"
                ):
                    ui.markdown("### No Dataset Runs Found").classes(
                        "mb-2 text-orange-700"
                    )
                    ui.label(
                        f"No dataset runs found for dataset '{self.wizard.selected_dataset}'"
                    ).classes("text-sm text-orange-600")
