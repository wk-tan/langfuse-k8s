from typing import Dict, List

import requests

from langfuse import propagate_attributes
from langfuse.model import (
    TextPromptClient,
)


def list_datasets(host, public_key, secret_key):
    url = f"{host}/api/public/v2/datasets"
    response = requests.get(
        url,
        auth=(
            public_key,
            secret_key,
        ),
    )
    if response.status_code == 200:
        datasets = response.json()
        dataset_names = [d["name"] for d in datasets["data"]]
        # Remove excessive logging: print("Dataset Names:", dataset_names)
    else:
        dataset_names = []
        print(
            f"Failed to retrieve datasets. Status code: {response.status_code} \n Error message: {response.text}"
        )

    return dataset_names


def list_prompts(host, public_key, secret_key, limit=100):
    url = f"{host}/api/public/v2/prompts"
    response = requests.get(
        url,
        params={"limit": limit},
        auth=(public_key, secret_key),
    )
    if response.status_code == 200:
        return [p["name"] for p in response.json().get("data", [])]
    print(
        f"Failed to retrieve prompts. Status code: {response.status_code} \n Error message: {response.text}"
    )
    return []


def create_prompt(client, prompt_name, prompt_config, prompt: str | list, prompt_type):
    new_prompt = client.create_prompt(
        name=prompt_name,
        config=prompt_config,
        prompt=prompt,
        type=prompt_type,
    )
    return new_prompt


def create_prompt_version_if_updated(
    client, prompt_name, text_prompt, chat_prompt, current_prompt_config
):
    existing_prompt = client.get_prompt(
        prompt_name, label="latest", cache_ttl_seconds=0
    )
    message_changed = False
    config_changed = current_prompt_config != existing_prompt.config
    prompt_type = "text"

    if isinstance(existing_prompt, TextPromptClient):
        current_prompt = text_prompt
        message_changed = current_prompt.strip() != existing_prompt.prompt.strip()

    else:  # isinstance(existing_prompt, ChatPromptClient):
        current_prompt = chat_prompt
        message_changed = current_prompt != existing_prompt.prompt
        prompt_type = "chat"

    if message_changed or config_changed:
        new_prompt = create_prompt(
            client, prompt_name, current_prompt_config, current_prompt, prompt_type
        )
        print(f"New version of prompt '{prompt_name}' created/updated in Langfuse.")
        return new_prompt
    else:
        print(f"Prompt '{prompt_name}' already exists in Langfuse.")
        return existing_prompt


def get_prompt_by_version(langfuse_client, prompt_name, version=None):
    """
    Get a prompt by name and version with proper error handling.

    Args:
        langfuse_client: Langfuse client instance
        prompt_name: Name of the prompt
        version: Version number (int or str) or None for latest

    Returns:
        Prompt object if found, None if not found

    Raises:
        Exception: Re-raises any non-404 errors for proper error handling
    """
    try:
        if version is not None:
            # Convert version to int if it's a string
            version_int = int(version) if isinstance(version, str) else version
            prompt = langfuse_client.get_prompt(
                prompt_name, version=version_int, cache_ttl_seconds=0
            )
        else:
            prompt = langfuse_client.get_prompt(
                prompt_name, label="latest", cache_ttl_seconds=0
            )
        return prompt
    except Exception as e:
        # Check if it's a version not found error
        if "not found" in str(e).lower() or "404" in str(e):
            return None
        # Re-raise other errors
        raise e


def compile_prompt(prompt, variants):
    formatted_prompt = prompt.compile(**variants)

    return formatted_prompt


async def wrap_langfuse_llm_run(
    run_llm,
    langfuse_client,
    root_span,
    prompt,
    variants,
    session_info=None,
    tags=None,
) -> str:
    """
    Wraps an LLM call with Langfuse tracing, optionally using an existing trace.

    Args:
        run_llm: The function that executes the LLM call.
                 Returns a dict with:
                 - {"result": text} (OpenAI via LiteLLM) - Langfuse auto-tracks usage/cost
                 - {"result": text, "usage_details": {...}} (Gemini via VertexAI) - needs explicit usage tracking
                 - {"result": text, "usage_details": {...}, "cost_details": {...}} (Gemini 2.5 Pro) - tiered pricing model
        langfuse_client: The Langfuse client instance for the target project.
        prompt: The prompt object/dict containing name, version, config.
        variants: Input variables used to compile the prompt.
        session_info: Optional dictionary with user/session identifiers.
        tags: Optional list of tags to attach to the trace.

    Returns:
        The output text from the LLM.

    Raises:
        Exception: Re-raises any exception caught during the LLM execution after logging it.

    Note:
        For Gemini models, usage_details are explicitly provided since Langfuse doesn't
        auto-track Gemini usage. For OpenAI models, Langfuse automatically tracks both
        usage and calculates costs using its built-in pricing calculator.
    """
    if session_info is None:
        session_info = {}

    formatted_prompt = compile_prompt(prompt, variants)

    input_variables = {
        "variable": {k: v for k, v in variants.items() if k in prompt.variables}
    }

    # if isinstance(prompt, TextPromptClient):
    #     input_values = {"prompt": formatted_prompt, **input_variables}
    # else:
    #     input_values = {"messages": formatted_prompt, **input_variables}

    langfuse_client.set_current_trace_io(input=input_variables)

    with propagate_attributes(
        trace_name="playground-llm-run",
        user_id=session_info.get("user_email", "anonymous"),
        session_id=session_info.get("session_id"),
        tags=tags,
    ):
        with langfuse_client.start_as_current_observation(
            as_type="generation",
            name=prompt.name,
            model=prompt.config.get("model", "unknown_model"),
            input=input_variables,
            model_parameters=prompt.config.get("parameters", {}),
            prompt=prompt,
        ) as generation:
            llm_result = await run_llm(formatted_prompt, prompt.config)

            # Extract output text from result dict
            output_text = llm_result["result"]

            # Build update params
            update_params = {"output": output_text}

            # Add usage_details if provided (Gemini models need explicit usage tracking)
            if "usage_details" in llm_result:
                update_params["usage_details"] = llm_result["usage_details"]

            # Add cost_details if provided (models with tiered pricing that Langfuse can't handle)
            if "cost_details" in llm_result:
                update_params["cost_details"] = llm_result["cost_details"]

            generation.update(**update_params)

    root_span.update(output=output_text)
    langfuse_client.set_current_trace_io(output=output_text)

    return output_text


def bulk_fetch_traces_by_run_names(
    langfuse_client, run_names: List[str]
) -> Dict[str, List]:
    """
    Bulk fetch all traces for multiple run_names to reduce API calls.

    Args:
        langfuse_client: Langfuse client instance
        run_names: List of run names to fetch traces for

    Returns:
        Dictionary mapping run_name to list of traces
        Format: {
            "prompt1-v1-20241201": [trace1, trace2, ...],
            "prompt2-v2-20241201": [trace3, trace4, ...]
        }
    """
    traces_by_run = {}

    for run_name in run_names:
        try:
            all_traces = []
            page = 1
            while True:
                traces = langfuse_client.api.trace.list(
                    tags=[run_name], limit=50, page=page
                )
                if not traces.data:
                    break
                all_traces.extend(traces.data)
                page += 1

            # Fetch all traces for this specific run_name and dataset
            traces_by_run[run_name] = all_traces
            print(f"Fetched {len(all_traces)} traces for run '{run_name}'")
        except Exception as e:
            print(f"Error fetching traces for run '{run_name}': {e}")
            traces_by_run[run_name] = []

    return traces_by_run


def check_dataset_items_via_run_items(
    langfuse_client,
    dataset_name: str,
    run_names: List[str],
    dataset_item_ids: List[str],
) -> Dict[str, Dict[str, bool]]:
    """
    Completeness check using `datasets.get_run` instead of paged `trace.list`.

    Each `datasets.get_run` call returns the run's `dataset_run_items` already
    mapped (dataset_item_id, trace_id), so one HTTP call per run is enough —
    no per-page paging, no trace body fetching.

    Args:
        langfuse_client: Langfuse client instance
        dataset_name: Source dataset name
        run_names: Run names to check
        dataset_item_ids: Item ids to check coverage for

    Returns:
        {run_name: {item_id: True/False, ...}, ...}
    """
    completion_status: Dict[str, Dict[str, bool]] = {}
    item_id_set = set(dataset_item_ids)

    for run_name in run_names:
        traced_item_ids: set[str] = set()
        try:
            run = langfuse_client.api.datasets.get_run(
                dataset_name=dataset_name, run_name=run_name
            )
            for it in getattr(run, "dataset_run_items", None) or []:
                item_id = getattr(it, "dataset_item_id", None)
                if item_id and item_id in item_id_set:
                    traced_item_ids.add(item_id)
        except Exception as e:
            print(f"Error fetching run '{run_name}' for completeness check: {e}")

        completion_status[run_name] = {
            item_id: item_id in traced_item_ids for item_id in dataset_item_ids
        }
        print(
            f"Run '{run_name}': {len(traced_item_ids)}/{len(dataset_item_ids)} items have traces"
        )

    return completion_status


def check_dataset_items_in_traces(
    traces_by_run: Dict[str, List], dataset_item_ids: List[str]
) -> Dict[str, Dict[str, bool]]:
    """
    Check which dataset items have traces for each run using pre-fetched data.

    Args:
        traces_by_run: Output from bulk_fetch_traces_by_run_names or cached data
        dataset_item_ids: List of dataset item IDs to check

    Returns:
        Dictionary mapping run_name to item_id completion status
        Format: {
            "prompt1-v1-20241201": {"item1": True, "item2": False, ...},
            "prompt2-v2-20241201": {"item1": True, "item2": True, ...}
        }
    """
    completion_status = {}
    dataset_item_ids_set = set(dataset_item_ids)  # Convert to set for faster lookup

    for run_name, traces in traces_by_run.items():
        completion_status[run_name] = {}

        # Create set of all dataset_item_ids that have traces for this run
        traced_item_ids = set()
        for trace in traces:
            # Handle both live trace objects and cached serialized data
            if isinstance(trace, dict):
                # Cached/serialized trace data - check metadata
                metadata = trace.get("metadata", {})
                item_id = metadata.get("dataset_item_id")
            else:
                # Live trace object - check metadata
                metadata = getattr(trace, "metadata", {})
                item_id = metadata.get("dataset_item_id") if metadata else None

            if item_id and item_id in dataset_item_ids_set:
                traced_item_ids.add(item_id)

        # Mark completion status for each item
        for item_id in dataset_item_ids:
            completion_status[run_name][item_id] = item_id in traced_item_ids

        print(
            f"Run '{run_name}': {len(traced_item_ids)}/{len(dataset_item_ids)} items have traces"
        )

    return completion_status


def get_trace_output(client, trace_id):
    trace = client.api.trace.get(trace_id)
    return trace.output


def create_dataset(langfuse_client, name, description=None):
    """
    Create a new dataset in Langfuse.

    Args:
        langfuse_client: Langfuse client instance
        name: Name of the dataset
        description: Optional description for the dataset

    Returns:
        Created dataset object
    """
    dataset = langfuse_client.create_dataset(name=name, description=description)
    return dataset


def create_or_update_dataset(langfuse_client, name, description=None):
    """
    Create a new dataset or get existing one if it already exists.

    Args:
        langfuse_client: Langfuse client instance
        name: Name of the dataset
        description: Optional description for the dataset

    Returns:
        Dataset object (created or existing)
    """
    existing_dataset = get_dataset(langfuse_client, name)
    if existing_dataset:
        return existing_dataset
    else:
        return create_dataset(langfuse_client, name, description)


def create_dataset_item(
    langfuse_client, dataset_name, input_data, expected_output=None, id=None
):
    """
    Create a new dataset item in Langfuse.

    Args:
        langfuse_client: Langfuse client instance
        dataset_name: Name of the dataset to add item to
        input_data: Input data for the dataset item
        expected_output: Optional expected output for the dataset item
        id: Optional id for the dataset item (for updates/replacements)

    Returns:
        Created dataset item object
    """
    kwargs = {
        "dataset_name": dataset_name,
        "input": input_data,
        "expected_output": expected_output,
    }

    if id is not None:
        kwargs["id"] = id

    dataset_item = langfuse_client.create_dataset_item(**kwargs)
    return dataset_item


def get_dataset(langfuse_client, dataset_name):
    """
    Get an existing dataset from Langfuse.

    Args:
        langfuse_client: Langfuse client instance
        dataset_name: Name of the dataset to retrieve

    Returns:
        Dataset object or None if not found
    """
    try:
        dataset = langfuse_client.get_dataset(dataset_name)
        return dataset
    except Exception:
        return None


def get_dataset_runs(langfuse_client, dataset_name):
    """
    Get all dataset runs for a specific dataset from Langfuse.

    Args:
        langfuse_client: Langfuse client instance
        dataset_name: Name of the dataset to get runs for

    Returns:
        Dataset runs object with .data attribute containing list of runs
    """
    try:
        dataset_runs = langfuse_client.api.datasets.get_runs(dataset_name=dataset_name)

        return dataset_runs.data
    except Exception as e:
        print(f"Error getting dataset runs for '{dataset_name}': {e}")

        return []
