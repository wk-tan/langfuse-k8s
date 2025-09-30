from typing import Dict, List

import requests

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


def list_prompts(client, limit=100):
    # https://github.com/orgs/langfuse/discussions/4009
    return [prompt.name for prompt in client.client.prompts.list(limit=limit).data]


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


# @observe(as_type="generation") # Removed decorator
async def wrap_langfuse_llm_run(
    run_llm,
    langfuse_client,
    prompt,
    variants,
    session_info=None,
    trace_id=None,
    dataset_id=None,
    dataset_item_id=None,
    dataset_run_name=None,
) -> str:
    """
    Wraps an LLM call with Langfuse tracing, optionally using an existing trace.

    Args:
        run_llm: The function that executes the LLM call and returns (output, usage, cost).
        langfuse_client: The Langfuse client instance for the target project.
        prompt: The prompt object/dict containing name, version, config.
        variants: Input variables used to compile the prompt.
        session_info: Optional dictionary with user/session identifiers.
        trace_id: An optional trace ID. If provided, generation will be attached to this trace.
        dataset_id: Optional dataset ID to include in tags.
        dataset_item_id: Optional dataset item ID to include in tags.

    Returns:
        The output text from the LLM.

    Raises:
        Exception: Re-raises any exception caught during the LLM execution after logging it.
    """
    if session_info is None:
        session_info = {}

    # Build tags with prompt name, version, model, and optional dataset tags
    tags = [prompt.name, prompt.version, prompt.config["model"]]
    if dataset_id:
        tags.append(dataset_id)
    if dataset_item_id:
        tags.append(dataset_item_id)
    if dataset_run_name:
        tags.append(dataset_run_name)

    trace = langfuse_client.trace(
        id=trace_id if trace_id else None,
        name="playground-llm-run",  # Or derive a more specific name
        user_id=session_info.get("user_email", "anonymous"),
        session_id=session_info.get("session_id"),
        tags=tags,
        # input=variants,
    )

    formatted_prompt = compile_prompt(prompt, variants)

    output_text, usage_details, cost_details = await run_llm(
        formatted_prompt, prompt.config
    )

    input_variables = {
        "variable": {k: v for k, v in variants.items() if k in prompt.variables}
    }

    if isinstance(prompt, TextPromptClient):
        input_values = {"prompt": formatted_prompt, **input_variables}
    else:
        input_values = {"messages": formatted_prompt, **input_variables}

    generation = trace.generation(
        name=prompt.name,
        model=prompt.config.get("model", "unknown_model"),
        input=input_variables,
        model_parameters=prompt.config.get("parameters", {}),
        prompt_name=prompt.name,
        prompt_version=prompt.version,
    )

    generation.end(
        output=output_text,
        usage_details=usage_details,
        cost_details=cost_details,
    )
    trace.update(
        input=input_values,
        output=output_text,
    )
    # Ensure client flushes data before function returns if needed, or rely on auto-flushing
    # langfuse.flush() # Optional: uncomment if immediate flushing is critical

    return output_text


def get_traces(
    langfuse_client,
    prompt_name=None,
    dataset_id=None,
    dataset_item_id=None,
    prompt_version=None,
    run_name=None,
):
    """
    Get traces from Langfuse filtered by tags.

    Args:
        langfuse_client: Langfuse client instance
        prompt_name: Optional prompt name tag to filter by
        dataset_id: Optional dataset ID tag to filter by
        dataset_item_id: Optional dataset item ID tag to filter by
        prompt_version: Optional prompt version tag to filter by
        run_name: Optional dataset run name tag to filter by

    Returns:
        List of trace IDs matching the specified tags
    """
    tags = []
    if prompt_name:
        tags.append(prompt_name)
    if prompt_version:
        tags.append(str(prompt_version))
    if dataset_id:
        tags.append(dataset_id)
    if dataset_item_id:
        tags.append(dataset_item_id)
    if run_name:
        tags.append(run_name)

    if not tags:
        # If no tags specified, return empty list
        return []

    traces = langfuse_client.fetch_traces(tags=tags)
    trace_ids = [t.id for t in traces.data]
    return trace_ids


def bulk_fetch_traces_by_run_names(
    langfuse_client, dataset_id: str, run_names: List[str]
) -> Dict[str, List]:
    """
    Bulk fetch all traces for multiple run_names to reduce API calls.

    Args:
        langfuse_client: Langfuse client instance
        dataset_id: Dataset ID to filter traces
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
            # Fetch all traces for this specific run_name and dataset
            tags = [dataset_id, run_name]
            traces = langfuse_client.fetch_traces(tags=tags)
            traces_by_run[run_name] = traces.data
            print(f"Fetched {len(traces.data)} traces for run '{run_name}'")
        except Exception as e:
            print(f"Error fetching traces for run '{run_name}': {e}")
            traces_by_run[run_name] = []

    return traces_by_run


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
                # Cached/serialized trace data
                tags = trace.get("tags", [])
            else:
                # Live trace object
                tags = getattr(trace, "tags", [])

            if tags:
                for tag in tags:
                    if tag in dataset_item_ids_set:
                        traced_item_ids.add(tag)

        # Mark completion status for each item
        for item_id in dataset_item_ids:
            completion_status[run_name][item_id] = item_id in traced_item_ids

        print(
            f"Run '{run_name}': {len(traced_item_ids)}/{len(dataset_item_ids)} items have traces"
        )

    return completion_status


def traces_exist(
    langfuse_client,
    prompt_name=None,
    dataset_id=None,
    dataset_item_id=None,
    prompt_version=None,
    run_name=None,
):
    """
    Check if traces exist without loading full trace data (memory optimized).

    Args:
        langfuse_client: Langfuse client instance
        prompt_name: Optional prompt name tag to filter by
        dataset_id: Optional dataset ID tag to filter by
        dataset_item_id: Optional dataset item ID tag to filter by
        prompt_version: Optional prompt version tag to filter by
        run_name: Optional dataset run name tag to filter by

    Returns:
        Boolean indicating if any traces exist matching the specified tags
    """
    tags = []
    if prompt_name:
        tags.append(prompt_name)
    if prompt_version:
        tags.append(str(prompt_version))
    if dataset_id:
        tags.append(dataset_id)
    if dataset_item_id:
        tags.append(dataset_item_id)
    if run_name:
        tags.append(run_name)

    if not tags:
        return False

    try:
        # Use limit=1 to minimize memory usage - we only need to know if any exist
        traces = langfuse_client.fetch_traces(tags=tags, limit=1)
        return len(traces.data) > 0
    except Exception:
        # If fetch fails, assume traces don't exist
        return False


def get_trace_output(client, trace_id):
    trace = client.fetch_trace(trace_id)
    return trace.data.output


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
        dataset_runs = langfuse_client.get_dataset_runs(dataset_name=dataset_name)
        return dataset_runs
    except Exception as e:
        print(f"Error getting dataset runs for '{dataset_name}': {e}")

        # Return empty-like object with .data attribute
        class EmptyRuns:
            def __init__(self):
                self.data = []

        return EmptyRuns()


# @observe()
# def run_llm_wrapper(prompt, variants, session_info):
#     llm_response = run_llm(prompt, variants, session_info)
#     return llm_response
