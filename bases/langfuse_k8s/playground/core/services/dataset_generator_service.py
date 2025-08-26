"""
Dataset Generator Service for Pulsifi Prompt Lab.

Handles the business logic for dataset generation including:
- Dataset information retrieval
- Prompt-dataset completeness validation
- Output collection and variable mapping
- New dataset generation and export
"""

from typing import Any, Dict, List, Set

from langfuse_k8s.langfuse.core import (
    create_dataset_item,
    create_or_update_dataset,
    get_dataset,
    get_dataset_runs,
    get_trace_output,
    get_traces,
)
from langfuse_k8s.playground.core.services.project_service import (
    get_langfuse_client_for_project,
)


class DatasetGeneratorService:
    """Service class for dataset generation operations."""

    def __init__(self):
        pass

    def get_dataset_info(self, project_name: str, dataset_name: str) -> Dict[str, Any]:
        """
        Get detailed information about a dataset including item count.

        Args:
            project_name: Name of the Langfuse project
            dataset_name: Name of the dataset

        Returns:
            Dictionary containing dataset info or error message
        """
        if not project_name or not dataset_name:
            return {"error": "Project and dataset name are required"}

        try:
            langfuse_client = get_langfuse_client_for_project(project_name)
            if not langfuse_client:
                return {
                    "error": f"Could not get Langfuse client for project: {project_name}"
                }

            # Use shared function to get dataset
            dataset = get_dataset(langfuse_client, dataset_name)
            if not dataset:
                return {"error": f"Dataset '{dataset_name}' not found"}

            item_count = len(dataset.items)

            return {
                "name": dataset_name,
                "description": f"Dataset from {project_name}",
                "item_count": item_count,
                "items": dataset.items,
            }

        except Exception as e:
            return {"error": f"Error loading dataset '{dataset_name}': {str(e)}"}

    def validate_prompt_completeness(
        self,
        project_name: str,
        selected_prompts: Set[str],
        dataset_name: str,
        prompt_versions: Dict[str, str] | None = None,
        selected_dataset_runs: Dict[str, str] | None = None,
    ) -> Dict[str, Any]:
        """
        Validate that all selected prompts have outputs for all dataset items.

        Note: UI validation ensures all selected prompts have matching dataset runs,
        so this method only uses selected_dataset_runs for filtering.

        Args:
            project_name: Name of the Langfuse project
            selected_prompts: Set of selected prompt names
            dataset_name: Name of the target dataset
            prompt_versions: Dict mapping prompt names to their versions (kept for compatibility)
            selected_dataset_runs: Dict mapping prompt names to their selected run names (required)

        Returns:
            Dictionary containing validation results
        """
        if prompt_versions is None:
            prompt_versions = {}
        if selected_dataset_runs is None:
            selected_dataset_runs = {}
        if not project_name or not selected_prompts or not dataset_name:
            return {"error": "Missing required parameters for validation"}

        try:
            langfuse_client = get_langfuse_client_for_project(project_name)
            if not langfuse_client:
                return {
                    "error": f"Could not get Langfuse client for project: {project_name}"
                }

            # Get dataset info
            dataset_info = self.get_dataset_info(project_name, dataset_name)
            if "error" in dataset_info:
                return dataset_info

            dataset_items = dataset_info["items"]
            item_count = len(dataset_items)

            validation_results = {}
            overall_complete = True
            missing_details = []

            # Check each prompt for completeness
            for prompt_name in selected_prompts:
                prompt_results = {
                    "complete_count": 0,
                    "total_count": item_count,
                    "missing_items": [],
                }

                # Check each dataset item for this prompt
                for item in dataset_items:
                    item_id = item.id

                    # Look for traces with specific run_name tag from selected dataset runs
                    # UI validation ensures selected_run_name is always available
                    selected_run_name = selected_dataset_runs.get(prompt_name)
                    trace_ids = get_traces(
                        langfuse_client,
                        dataset_id=dataset_name,
                        dataset_item_id=item_id,
                        run_name=selected_run_name,
                    )

                    if trace_ids:
                        # Traces exist, so output is available
                        prompt_results["complete_count"] += 1
                    else:
                        # No traces found, mark as missing
                        prompt_results["missing_items"].append(item_id)

                validation_results[prompt_name] = prompt_results

                # Track overall completeness
                if prompt_results["complete_count"] < item_count:
                    overall_complete = False
                    missing_count = item_count - prompt_results["complete_count"]
                    missing_details.append(
                        {
                            "prompt": prompt_name,
                            "missing_count": missing_count,
                            "missing_items": prompt_results["missing_items"],
                        }
                    )

            return {
                "overall_complete": overall_complete,
                "results": validation_results,
                "missing_details": missing_details,
                "dataset_item_count": item_count,
            }

        except Exception as e:
            return {"error": f"Error during validation: {str(e)}"}

    def collect_prompt_outputs(
        self,
        project_name: str,
        selected_prompts: Set[str],
        dataset_name: str,
        variable_mappings: Dict[str, str],
        prompt_versions: Dict[str, str] | None = None,
        selected_original_variables: Set[str] | None = None,
        selected_dataset_runs: Dict[str, str] | None = None,
    ) -> Dict[str, Any]:
        """
        Collect outputs from all selected prompts for dataset generation.

        Note: UI validation ensures all selected prompts have matching dataset runs,
        so this method only uses selected_dataset_runs for filtering.

        Args:
            project_name: Name of the Langfuse project
            selected_prompts: Set of selected prompt names
            dataset_name: Name of the target dataset
            variable_mappings: Mapping of prompt names to variable names
            prompt_versions: Dict mapping prompt names to their versions (kept for compatibility)
            selected_original_variables: Set of original variable names to include
            selected_dataset_runs: Dict mapping prompt names to their selected run names (required)

        Returns:
            Dictionary containing collected outputs or error message
        """
        if prompt_versions is None:
            prompt_versions = {}
        if selected_original_variables is None:
            selected_original_variables = set()
        if selected_dataset_runs is None:
            selected_dataset_runs = {}
        if not project_name or not selected_prompts or not dataset_name:
            return {"error": "Missing required parameters for output collection"}

        try:
            langfuse_client = get_langfuse_client_for_project(project_name)
            if not langfuse_client:
                return {
                    "error": f"Could not get Langfuse client for project: {project_name}"
                }

            # Get dataset info
            dataset_info = self.get_dataset_info(project_name, dataset_name)
            if "error" in dataset_info:
                return dataset_info

            dataset_items = dataset_info["items"]
            collected_data = []

            # Process each dataset item - create separate entries for multiple traces
            for item in dataset_items:
                item_id = item.id
                base_item_data = {"item_id": item_id, "item_input": item.input}

                # Add selected original variables to base data
                if (
                    selected_original_variables
                    and hasattr(item, "input")
                    and isinstance(item.input, dict)
                ):
                    for var_name in selected_original_variables:
                        if var_name in item.input:
                            base_item_data[var_name] = item.input[var_name]

                # Get all traces for all prompts first to determine combinations
                all_trace_combinations = []

                for prompt_name in selected_prompts:
                    variable_name = variable_mappings.get(prompt_name, prompt_name)

                    # Use selected dataset run (UI validation ensures this is always available)
                    selected_run_name = selected_dataset_runs.get(prompt_name)
                    trace_ids = get_traces(
                        langfuse_client,
                        dataset_id=dataset_name,
                        dataset_item_id=item_id,
                        run_name=selected_run_name,
                    )

                    # Collect all outputs for this prompt-version-item combination
                    if trace_ids:
                        for trace_id in trace_ids:
                            try:
                                trace_output = get_trace_output(
                                    langfuse_client, trace_id
                                )
                                all_trace_combinations.append(
                                    {
                                        "variable_name": variable_name,
                                        "output": str(trace_output)
                                        if trace_output is not None
                                        else "",
                                        "trace_id": trace_id,
                                    }
                                )
                            except Exception as e:
                                all_trace_combinations.append(
                                    {
                                        "variable_name": variable_name,
                                        "output": f"Error: {str(e)}",
                                        "trace_id": trace_id,
                                    }
                                )
                    else:
                        all_trace_combinations.append(
                            {
                                "variable_name": variable_name,
                                "output": f"No trace found for run: {selected_run_name}",
                                "trace_id": None,
                            }
                        )

                # Group by variable name and create separate entries for multiple outputs
                variable_outputs = {}
                for combo in all_trace_combinations:
                    var_name = combo["variable_name"]
                    if var_name not in variable_outputs:
                        variable_outputs[var_name] = []
                    variable_outputs[var_name].append(combo)

                # Create cross-product of all variable combinations
                import itertools

                if variable_outputs:
                    # Get all combinations
                    var_names = list(variable_outputs.keys())
                    var_combinations = list(
                        itertools.product(*[variable_outputs[var] for var in var_names])
                    )

                    for combination in var_combinations:
                        item_data = base_item_data.copy()
                        for i, var_name in enumerate(var_names):
                            item_data[var_name] = combination[i]["output"]
                        collected_data.append(item_data)
                else:
                    # No outputs found, add empty item
                    collected_data.append(base_item_data)

            return {
                "collected_data": collected_data,
                "item_count": len(collected_data),
                "variable_names": list(variable_mappings.values()),
            }

        except Exception as e:
            return {"error": f"Error collecting outputs: {str(e)}"}

    def generate_new_dataset(
        self,
        project_name: str,
        new_dataset_name: str,
        description: str,
        collected_data: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Generate a new dataset in Langfuse from collected outputs.

        Args:
            project_name: Name of the Langfuse project
            new_dataset_name: Name for the new dataset
            description: Description for the new dataset
            collected_data: List of data items to include in the dataset

        Returns:
            Dictionary containing generation results or error message
        """
        if not project_name or not new_dataset_name or not collected_data:
            return {"error": "Missing required parameters for dataset generation"}

        try:
            langfuse_client = get_langfuse_client_for_project(project_name)
            if not langfuse_client:
                return {
                    "error": f"Could not get Langfuse client for project: {project_name}"
                }

            # Create new dataset or get existing one for replacement
            new_dataset = create_or_update_dataset(
                langfuse_client, name=new_dataset_name, description=description
            )

            # Add items to the new dataset
            created_items = []
            for item_data in collected_data:
                # Remove item_id and item_input from the data to be saved
                clean_data = {
                    k: v
                    for k, v in item_data.items()
                    if k not in ["item_id", "item_input"]
                }

                # Create dataset item using shared function with id parameter
                # Add "from-" prefix and dataset name suffix to make it unique and trackable
                original_item_id = item_data.get("item_id")
                prefixed_item_id = (
                    f"from-{original_item_id}-{new_dataset_name}"
                    if original_item_id
                    else None
                )
                dataset_item = create_dataset_item(
                    langfuse_client,
                    dataset_name=new_dataset_name,
                    input_data=clean_data,
                    expected_output=None,  # No expected output for generated datasets
                    id=prefixed_item_id,  # Use prefixed item_id for uniqueness and tracking
                )
                created_items.append(dataset_item)

            return {
                "success": True,
                "dataset_name": new_dataset_name,
                "items_created": len(created_items),
                "dataset_id": new_dataset.id if hasattr(new_dataset, "id") else None,
            }

        except Exception as e:
            return {"error": f"Error generating dataset: {str(e)}"}

    def get_generation_preview(
        self, collected_data: List[Dict[str, Any]], limit: int = 2
    ) -> Dict[str, Any]:
        """
        Generate a preview of what the new dataset will look like.

        Args:
            collected_data: List of collected data items
            limit: Number of items to include in preview

        Returns:
            Dictionary containing preview data
        """
        if not collected_data:
            return {"preview_items": [], "total_items": 0}

        preview_items = []
        for i, item_data in enumerate(collected_data[:limit]):
            # Create a clean preview without internal fields
            preview_item = {}
            for key, value in item_data.items():
                if key not in ["item_id", "item_input"]:
                    # Truncate long values for preview
                    if isinstance(value, str) and len(value) > 100:
                        preview_item[key] = value[:100] + "..."
                    else:
                        preview_item[key] = value

            preview_items.append({"index": i + 1, "data": preview_item})

        return {
            "preview_items": preview_items,
            "total_items": len(collected_data),
            "variable_count": len(
                [
                    k
                    for k in collected_data[0].keys()
                    if k not in ["item_id", "item_input"]
                ]
            )
            if collected_data
            else 0,
        }

    def check_dataset_exists(self, project_name: str, dataset_name: str) -> bool:
        """
        Check if a dataset exists in Langfuse.

        Args:
            project_name: Name of the Langfuse project
            dataset_name: Name of the dataset to check

        Returns:
            True if dataset exists, False otherwise
        """
        try:
            langfuse_client = get_langfuse_client_for_project(project_name)
            if not langfuse_client:
                return False

            # Use shared function to check if dataset exists
            dataset = get_dataset(langfuse_client, dataset_name)
            return dataset is not None

        except Exception:
            return False

    def get_dataset_runs(self, project_name: str, dataset_name: str) -> Dict[str, Any]:
        """
        Get all dataset runs for a specific dataset.

        Args:
            project_name: Name of the Langfuse project
            dataset_name: Name of the dataset

        Returns:
            Dictionary containing run information or error message
            Format: {
                "runs": [
                    {"name": "prompt-name-1", "description": "Run description"},
                    ...
                ],
                "runs_by_prompt": {
                    "prompt-name": ["prompt-name-1", "prompt-name-2"],
                    ...
                }
            }
        """
        if not project_name or not dataset_name:
            return {"error": "Project and dataset name are required"}

        try:
            langfuse_client = get_langfuse_client_for_project(project_name)
            if not langfuse_client:
                return {
                    "error": f"Could not get Langfuse client for project: {project_name}"
                }

            # Get dataset runs using core function
            dataset_runs = get_dataset_runs(langfuse_client, dataset_name)

            runs_list = []
            runs_by_prompt = {}

            for run in dataset_runs.data:
                run_name = run.name
                runs_list.append(
                    {
                        "name": run_name,
                        "description": getattr(run, "description", "")
                        or f"Dataset run: {run_name}",
                    }
                )

                # Group runs by prompt.name-prompt.version (format: prompt.name-prompt.version-timestamp)
                # Extract prompt.name-prompt.version by removing the timestamp (last part after final dash)
                parts = run_name.rsplit("-", 1)
                if len(parts) >= 2:
                    prompt_name_version = parts[0]  # This is prompt.name-prompt.version
                    if prompt_name_version not in runs_by_prompt:
                        runs_by_prompt[prompt_name_version] = []
                    runs_by_prompt[prompt_name_version].append(run_name)
                else:
                    # If no timestamp suffix, use the full name as prompt name-version
                    if run_name not in runs_by_prompt:
                        runs_by_prompt[run_name] = []
                    runs_by_prompt[run_name].append(run_name)

            return {
                "runs": runs_list,
                "runs_by_prompt": runs_by_prompt,
                "total_runs": len(runs_list),
            }

        except Exception as e:
            return {"error": f"Failed to get dataset runs: {str(e)}"}


# Global instance for use throughout the application
dataset_generator_service = DatasetGeneratorService()
