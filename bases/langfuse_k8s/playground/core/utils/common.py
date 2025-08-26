import json
import re

from langfuse_k8s.gcp.vertexai.core import run_vertexai_llm
from langfuse_k8s.langfuse.core import wrap_langfuse_llm_run
from langfuse_k8s.settings.core import PromptPlaygroundSettings

settings = PromptPlaygroundSettings()  # pyright: ignore


def run_llm_wrapper(
    langfuse_client,
    prompt,
    variants,
    session_info,
    trace_id=None,
    cached_content=None,
    dataset_id=None,
    dataset_item_id=None,
    dataset_run_name=None,
) -> str:
    print("use_cag", cached_content)
    if prompt.config["provider"] == "Google":
        run_llm = run_vertexai_llm(cached_content)
        llm_response = wrap_langfuse_llm_run(
            run_llm,
            langfuse_client,
            prompt,
            variants,
            session_info,
            trace_id,
            dataset_id,
            dataset_item_id,
            dataset_run_name,
        )

    else:
        llm_response = f"Run LLM on {prompt} and {variants} on session {session_info}."

        if prompt.config.get("schemas"):
            llm_response = """
        ```json
        {"some_schema_lor": "{llm_response}"}
        ```
        """

    return llm_response


def extract_json_from_markdown(text: str) -> dict:
    """
    Extracts a JSON object embedded within a Markdown code block.

    Searches for a ```json ... ``` block in the input text and parses the
    content within it as JSON.

    Args:
        text: The input string containing the Markdown with embedded JSON.

    Returns:
        A dictionary representing the parsed JSON object.

    Raises:
        ValueError: If no valid JSON block is found in the text.
    """
    match = re.search(r"```json\s*(\{.*?\})\s*```", text, re.DOTALL)
    if not match:
        raise ValueError("No valid JSON block found.")
    json_text = match.group(1)
    return json.loads(json_text)


def generate_pretty_markdown(data: dict) -> str:
    """
    Formats a dictionary into a simple, human-readable Markdown string.

    Each key-value pair is represented with the key as a bold header
    followed by the value on the next line.

    Args:
        data: The dictionary to format.

    Returns:
        A string formatted in Markdown.
    """
    lines = []
    for key, value in data.items():
        lines.append(f"**{key}**\n")
        lines.append(f"{value}\n")
    return "\n".join(lines)


def reformat_to_pretty_markdown(text: str) -> str:
    """
    Extracts JSON from Markdown and reformats it into pretty Markdown.

    Combines `extract_json_from_markdown` and `generate_pretty_markdown`.

    Args:
        text: The input string containing Markdown with embedded JSON.

    Returns:
        A string containing the reformatted data in Markdown.

    Raises:
        ValueError: If no valid JSON block is found in the text.
    """
    data = extract_json_from_markdown(text)
    return generate_pretty_markdown(data)


def format_upstream_prompt_var_name(prompt_name):
    return f"upstream_{prompt_name.replace('-', '_')}"
