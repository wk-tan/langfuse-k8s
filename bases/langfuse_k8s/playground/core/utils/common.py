import json
import re

from langfuse_k8s.gcp.vertexai.core import run_vertexai_llm
from langfuse_k8s.langfuse.core import wrap_langfuse_llm_run
from langfuse_k8s.litellm.core import check_model_supports_json_schema, run_litellm_llm
from langfuse_k8s.settings.core import PromptPlaygroundSettings

settings = PromptPlaygroundSettings()  # pyright: ignore


async def run_llm_wrapper(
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
        llm_response = await wrap_langfuse_llm_run(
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
    elif prompt.config["provider"] == "OpenAI":
        # OpenAI provider uses LiteLLM for execution (no caching support)
        run_llm = run_litellm_llm(None)
        llm_response = await wrap_langfuse_llm_run(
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
    Extracts JSON from text and reformats it into pretty Markdown.

    Handles both:
    1. JSON wrapped in markdown code blocks (```json...```)
    2. Pure JSON text (from GenAI SDK response_schema)

    Args:
        text: The input string containing JSON (with or without markdown wrapper).

    Returns:
        A string containing the reformatted data in Markdown.

    Raises:
        ValueError: If no valid JSON is found in the text.
    """
    # First try to extract from markdown code block
    try:
        data = extract_json_from_markdown(text)
        return generate_pretty_markdown(data)
    except ValueError:
        # If no markdown block found, try parsing as pure JSON
        try:
            data = json.loads(text.strip())
            return generate_pretty_markdown(data)
        except (json.JSONDecodeError, ValueError) as e:
            raise ValueError(
                f"No valid JSON found in text. Neither markdown-wrapped nor pure JSON format detected. Error: {e}"
            )


def format_upstream_prompt_var_name(prompt_name):
    return f"upstream_{prompt_name.replace('-', '_')}"


def validate_schema_compatibility(
    model: str | None, provider: str | None, has_schema: bool
) -> tuple[bool, str]:
    """
    Validate if the current model supports JSON schema before running LLM.

    Args:
        model: Model name to check
        provider: Provider name (Google, OpenAI)
        has_schema: Whether user has defined a schema

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not has_schema:
        return True, ""  # No schema to validate

    if not model:
        return False, "No model selected. Please select a model before running."

    try:
        # Check schema support based on provider
        if provider == "OpenAI":
            supports_schema = check_model_supports_json_schema(model)
        elif provider == "Google":
            # Google VertexAI models generally support JSON schema via response_schema
            supports_schema = True  # Most Gemini models support structured output
        else:
            supports_schema = False

        if not supports_schema:
            return False, (
                f"Model '{model}' does not support JSON schema structured output.\n\n"
                f"Please either:\n"
                f"• Switch to a compatible model (e.g., gpt-4, gemini-1.5-pro)\n"
                f"• Remove the JSON schema from the Schema tab\n\n"
                f"This prevents unnecessary API costs for unsupported requests."
            )

        return True, ""

    except Exception as e:
        return False, f"Error validating schema compatibility: {str(e)}"


def format_prompt_for_display(formatted_prompt) -> str:
    """
    Format a prompt (text or chat messages) for display in the UI.

    Args:
        formatted_prompt: Either a string (text prompt) or list of dicts (chat messages)

    Returns:
        A formatted string suitable for display
    """
    if isinstance(formatted_prompt, str):
        # Text prompt - return as-is
        return formatted_prompt
    elif isinstance(formatted_prompt, list):
        # Chat prompt - format as readable conversation
        lines = []
        for message in formatted_prompt:
            role = message.get("role", "unknown")
            content = message.get("content", "")
            lines.append(f"**{role.title()}:**\n{content}")
        return "\n\n".join(lines)
    else:
        # Fallback for unexpected formats
        return str(formatted_prompt)
