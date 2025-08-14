import requests

from langfuse.model import (
    ChatPromptClient,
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
        print("Dataset Names:", dataset_names)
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


def compile_prompt(prompt, variants):
    formatted_prompt = prompt.compile(**variants)

    if isinstance(prompt, ChatPromptClient):
        formatted_prompt = "\n".join(
            [
                f"{msg['role'].capitalize()}: {msg['content']}"
                for msg in formatted_prompt
            ]
        )

    return formatted_prompt


# @observe(as_type="generation") # Removed decorator
def wrap_langfuse_llm_run(
    run_llm, langfuse_client, prompt, variants, session_info=None, trace_id=None
) -> str:
    """
    Wraps an LLM call with Langfuse tracing, optionally using an existing trace.

    Args:
        run_llm: The function that executes the LLM call and returns (output, usage, cost).
        langfuse_client: The Langfuse client instance for the target project.
        prompt: The prompt object/dict containing name, version, config.
        variants: Input variables used to compile the prompt.
        session_info: Optional dictionary with user/session identifiers.
        existing_trace: An optional Langfuse Trace object. If provided, generation
                        will be attached to this trace. Otherwise, a new trace is created.

    Returns:
        The output text from the LLM.

    Raises:
        Exception: Re-raises any exception caught during the LLM execution after logging it.
    """
    if session_info is None:
        session_info = {}

    trace = langfuse_client.trace(
        id=trace_id if trace_id else None,
        name="playground-llm-run",  # Or derive a more specific name
        user_id=session_info.get("user_email", "anonymous"),
        session_id=session_info.get("session_id"),
        tags=[prompt.name, prompt.version, prompt.config["model"]],
        input=variants,
    )

    formatted_prompt = compile_prompt(prompt, variants)

    output_text, usage_details, cost_details = run_llm(formatted_prompt, prompt.config)

    generation = trace.generation(
        name=prompt.name,
        model=prompt.config.get("model", "unknown_model"),
        input=variants,
        model_parameters=prompt.config.get("parameters", {}),
        # prompt=formatted_prompt,  # Log the actual compiled prompt
        prompt_name=prompt.name,
        prompt_version=prompt.version,
    )

    generation.end(
        output=output_text,
        usage_details=usage_details,
        cost_details=cost_details,
    )
    trace.update(
        output=output_text,
    )
    # Ensure client flushes data before function returns if needed, or rely on auto-flushing
    # langfuse.flush() # Optional: uncomment if immediate flushing is critical

    return output_text


def get_traces(langfuse_client, prompt_name):
    traces = langfuse_client.fetch_traces(tags=[prompt_name])
    trace_ids = [t.id for t in traces.data]
    return trace_ids


def get_trace_output(client, trace_id):
    trace = client.fetch_trace(trace_id)
    return trace.data.output


# @observe()
# def run_llm_wrapper(prompt, variants, session_info):
#     llm_response = run_llm(prompt, variants, session_info)
#     return llm_response
