"""
Dataset Service for Pulsifi Prompt Lab.
Handles dataset loading, testing, and management for NiceGUI interface.
"""

import traceback
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

from langfuse_k8s.langfuse.core import (
    compile_prompt,
)
from langfuse_k8s.playground.config.settings import app_settings
from langfuse_k8s.playground.core.services.project_service import (
    get_langfuse_client_for_project,
)
from langfuse_k8s.playground.core.services.shared_prompt_utils import (
    create_or_update_prompt,
    prepare_session_info,
)
from langfuse_k8s.playground.core.utils.common import (
    format_prompt_for_display,
    reformat_to_pretty_markdown,
    run_llm_wrapper,
)


class DatasetService:
    """Handles dataset loading and testing for NiceGUI interface."""

    def __init__(self):
        self.current_dataset = None
        self.current_dataset_name = None  # Store dataset name for tagging
        self.dataset_items = []
        self.dataset_headers = []
        self.selected_items = set()

    def load_dataset(self, project_name: str, dataset_name: str) -> Dict[str, Any]:
        """
        Load dataset items from Langfuse.

        Args:
            project_name: Name of the project
            dataset_name: Name of the dataset to load

        Returns:
            Dictionary containing dataset items and metadata
        """
        if not project_name or not dataset_name:
            return {"error": "Project and dataset name are required"}

        try:
            langfuse_client = get_langfuse_client_for_project(project_name)
            if not langfuse_client:
                return {
                    "error": f"Could not get Langfuse client for project: {project_name}"
                }

            dataset = langfuse_client.get_dataset(dataset_name)

            # Extract items and their inputs
            items_input = [item.input for item in dataset.items]
            item_ids = [item.id for item in dataset.items]

            # Get all unique keys for headers
            headers = set()
            for item in items_input:
                headers.update(item.keys())

            # Prepare dataset items for display
            display_items = []
            for i, (item_input, item_id) in enumerate(zip(items_input, item_ids)):
                display_item = {
                    "langfuse_id": item_id,  # Use separate field for Langfuse ID
                    "index": i,
                    "selected": False,
                    "data": item_input,
                }

                # Add display values for each header
                for header in headers:
                    value = item_input.get(header, "")
                    # Truncate long values
                    if (
                        isinstance(value, str)
                        and len(value) > app_settings.MAX_DATASET_ITEM_CHAR
                    ):
                        value = value[: app_settings.MAX_DATASET_ITEM_CHAR] + " ..."
                    display_item[header] = value

                display_items.append(display_item)

            self.current_dataset = dataset
            self.current_dataset_name = dataset_name  # Store dataset name
            self.dataset_items = display_items
            self.dataset_headers = headers
            self.selected_items = set()

            return {
                "items": display_items,
                "headers": headers,
                "variables": headers,  # Available variables
                "count": len(display_items),
            }

        except Exception as e:
            traceback.print_exc()
            return {"error": f"Error loading dataset '{dataset_name}': {str(e)}"}

    def toggle_item_selection(self, item_index: int, selected: bool):
        """Toggle selection state of a dataset item."""
        if 0 <= item_index < len(self.dataset_items):
            self.dataset_items[item_index]["selected"] = selected
            if selected:
                self.selected_items.add(item_index)
            else:
                self.selected_items.discard(item_index)

    def select_all_items(self, selected: bool):
        """Select or deselect all dataset items."""
        self.selected_items = set()
        for i, item in enumerate(self.dataset_items):
            item["selected"] = selected
            if selected:
                self.selected_items.add(i)

    def get_selected_items(self) -> List[Dict[str, Any]]:
        """Get currently selected dataset items."""
        return [
            self.dataset_items[i]
            for i in self.selected_items
            if i < len(self.dataset_items)
        ]

    async def run_dataset_tests(
        self,
        project_name: str,
        prompt_name: str,
        prompt_type: str,
        messages: List[Dict[str, str]],
        schema_items: List[Dict[str, str]],
        upstream_items: List[Dict[str, str]],
        model_config: Dict[str, Any],
        cached_doc: Optional[str] = None,
        user_email: str = "playground_user",
        session_id: str = "playground_session",
        on_result_callback: Optional[Callable] = None,
    ) -> Tuple[Optional[List[Dict[str, str]]], Optional[str]]:
        """
        Run tests on selected dataset items.

        Returns:
            Tuple of (results_list, error_message)
        """
        try:
            if not project_name:
                raise ValueError("No project selected")

            if not prompt_name:
                raise ValueError("No prompt selected")

            selected_items = self.get_selected_items()
            if not selected_items:
                raise ValueError(
                    "No rows selected. Please select at least one row to proceed"
                )

            # Get Langfuse client
            langfuse_client = get_langfuse_client_for_project(project_name)
            if not langfuse_client:
                raise ValueError(
                    f"Could not get Langfuse client for project: {project_name}"
                )

            # Use shared function to create/update prompt and get all needed components
            prompt, prompt_config, error = create_or_update_prompt(
                langfuse_client=langfuse_client,
                prompt_name=prompt_name,
                prompt_type=prompt_type,
                messages=messages,
                schema_items=schema_items,
                model_config=model_config,
                user_email=user_email,
                cached_doc=cached_doc,
            )

            if error or not prompt or not prompt_config:
                raise ValueError(error)

            session_info = prepare_session_info(user_email, session_id)

            results = []
            cached_content = cached_doc if cached_doc else None
            schemas = prompt_config.get("schemas", {})

            # Generate single run_name timestamp for entire batch
            batch_timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            run_name = f"{prompt.name}-{prompt.version}-{batch_timestamp}"

            # Get dataset items by ID
            if not self.current_dataset:
                raise ValueError("No dataset loaded")
            id_item_map = {item.id: item for item in self.current_dataset.items}

            for selected_item in selected_items:
                item_id = selected_item[
                    "langfuse_id"
                ]  # Use the correct Langfuse ID field
                if item_id not in id_item_map:
                    raise ValueError(
                        f"Dataset item ID '{item_id}' not found in the loaded dataset"
                    )
                dataset_item = id_item_map[item_id]
                variables = dataset_item.input.copy()

                # Run with dataset item observation using the shared run_name
                with langfuse_client.start_as_current_observation(
                    as_type="span",
                    name="dataset-item-run",
                ) as root_span:
                    langfuse_client.api.dataset_run_items.create(
                        run_name=run_name,
                        dataset_item_id=dataset_item.id,
                        trace_id=langfuse_client.get_current_trace_id(),
                        observation_id=langfuse_client.get_current_observation_id(),
                    )
                    try:
                        llm_output = await run_llm_wrapper(
                            langfuse_client,
                            root_span,
                            prompt,
                            variables,
                            session_info=session_info,
                            cached_content=cached_content,
                            dataset_run_name=run_name,
                        )

                        if schemas:
                            try:
                                llm_output = reformat_to_pretty_markdown(llm_output)
                            except Exception as e:
                                print(f"Error formatting output: {e}")

                    except Exception as e:
                        llm_output = f"Error during LLM execution: {str(e)}"
                        print(f"Error during LLM execution: {e}")
                        traceback.print_exc()

                # Format the prompt for display (handles both text and chat formats)
                formatted_prompt = compile_prompt(prompt, variables)
                display_input = format_prompt_for_display(formatted_prompt)
                result_item = {"input": display_input, "output": llm_output}
                results.append(result_item)

                # Call the callback with the new result for progressive display
                if on_result_callback:
                    try:
                        on_result_callback(result_item)
                    except Exception as callback_error:
                        print(f"Error in result callback: {callback_error}")
                        # Don't let callback errors stop the test execution

            langfuse_client.flush()

            return results, None

        except Exception as e:
            traceback.print_exc()
            return None, str(e)


# Global instance for use throughout the application
dataset_service = DatasetService()
