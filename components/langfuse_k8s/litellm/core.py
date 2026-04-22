from typing import Any, Dict, List

from litellm import acompletion
from litellm.litellm_core_utils.get_supported_openai_params import (
    get_supported_openai_params,
)
from litellm.utils import supports_response_schema

# Configure LiteLLM for JSON Schema validation
# litellm.enable_json_schema_validation = True
# litellm.set_verbose = True  # Enable verbose logging for debugging

# Note: Cost calculation is now handled by Langfuse's built-in pricing calculator


def check_model_supports_json_schema(model: str) -> bool:
    """
    Check if a model supports JSON schema response format.

    Args:
        model: Model name to check

    Returns:
        True if model supports JSON schema, False otherwise
    """
    try:
        # Check if model supports response_format parameter
        supported_params = get_supported_openai_params(model=model)
        if supported_params is None or "response_format" not in supported_params:
            return False

        # Check if model supports JSON schema specifically
        return supports_response_schema(model=model)
    except Exception as e:
        print(f"Warning: Could not check JSON schema support for {model}: {e}")
        return False


def format_openai_json_schema(json_schema: Dict[str, Any]) -> Dict[str, Any]:
    """
    Format JSON schema for OpenAI-compatible models.

    Args:
        json_schema: Standard JSON schema dictionary

    Returns:
        OpenAI-formatted response_format dictionary
    """
    # Ensure schema has additionalProperties: false for OpenAI strict mode
    schema_copy = json_schema.copy()
    if schema_copy.get("type") == "object":
        schema_copy["additionalProperties"] = False

    return {
        "type": "json_schema",
        "json_schema": {
            "name": "response_schema",
            "schema": schema_copy,
            "strict": True,
        },
    }


def convert_to_litellm_messages(formatted_prompt) -> List[Dict[str, str]]:
    """
    Convert formatted prompt to LiteLLM messages format.

    Args:
        formatted_prompt: Either list of messages or string

    Returns:
        List of message dictionaries for LiteLLM
    """
    if isinstance(formatted_prompt, list):
        # Already in chat format, return as-is (LiteLLM handles system messages naturally)
        return formatted_prompt
    else:
        # Text format, convert to user message
        return [{"role": "user", "content": str(formatted_prompt)}]


def build_litellm_config(prompt_config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build LiteLLM completion configuration from prompt config.

    Args:
        prompt_config: Prompt configuration dictionary

    Returns:
        Dictionary with LiteLLM completion parameters
    """
    config = {
        "model": prompt_config["model"],
        "max_tokens": prompt_config["parameters"]["max_output_tokens"],
        "temperature": prompt_config["parameters"]["temperature"],
    }

    # Add JSON Schema configuration if present and supported
    if prompt_config.get("schemas"):
        json_schema = prompt_config["schemas"]

        # Check if model supports JSON schema
        config["response_format"] = format_openai_json_schema(json_schema)

    return config


def run_litellm_llm(cache_name: str | None = None):
    """
    Create a LiteLLM wrapper function compatible with the existing interface.

    Args:
        cache_name: Optional cache name (not used in LiteLLM, kept for compatibility)

    Returns:
        Function that executes LiteLLM completion
    """

    async def async_wrapper(formatted_prompt, prompt_config: dict):
        # Convert prompt to messages format
        messages = convert_to_litellm_messages(formatted_prompt)

        # Build LiteLLM configuration (no need to extract system - LiteLLM handles it)
        litellm_config = build_litellm_config(prompt_config)

        # Execute LiteLLM async completion
        response = await acompletion(messages=messages, **litellm_config)

        # print(f"Submitted messages: {messages}")
        print(f"LiteLLM config: {litellm_config}")
        # print(response)

        # Extract response text
        response_text = response.choices[0].message.content  # pyright: ignore

        # Check for empty response and provide helpful guidance
        if not response_text or response_text.strip() == "":
            finish_reason = response.choices[0].finish_reason  # pyright: ignore
            model = litellm_config["model"]

            # Build helpful error message based on finish reason
            if finish_reason == "length":
                reasoning_models = ["gpt-5", "o3-", "chatgpt-5"]
                is_reasoning_model = any(
                    reasoning_model in model.lower()
                    for reasoning_model in reasoning_models
                )

                if is_reasoning_model:
                    error_msg = (
                        f"Empty response from {model}. "
                        f"Reason: '{finish_reason}' - All tokens were likely consumed by reasoning. "
                        f"Solution: Increase max tokens significantly (try 2000-5000) for reasoning models."
                    )
                else:
                    error_msg = (
                        f"Empty response from {model}. "
                        f"Reason: '{finish_reason}' - Token limit reached before completion. "
                        f"Solution: Increase max tokens or shorten your prompt."
                    )
            elif finish_reason == "content_filter":
                error_msg = (
                    f"Empty response from {model}. "
                    f"Reason: '{finish_reason}' - Content was filtered. "
                    f"Solution: Modify your prompt to avoid triggering content filters."
                )
            elif finish_reason == "stop":
                error_msg = (
                    f"Empty response from {model}. "
                    f"Reason: '{finish_reason}' - Model stopped without generating content. "
                    f"Solution: Try rephrasing your prompt or adjusting temperature."
                )
            else:
                error_msg = (
                    f"Empty response from {model}. "
                    f"Reason: '{finish_reason}'. "
                    f"Solution: Check your prompt and model settings."
                )

            # Raise as an error to force user attention
            raise ValueError(error_msg)

        # Extract token usage so Langfuse displays it for every provider,
        # including Anthropic where auto-tracking doesn't fire.
        result: Dict[str, Any] = {"result": response_text}
        usage = getattr(response, "usage", None)
        if usage is not None:
            prompt_tokens = getattr(usage, "prompt_tokens", None)
            completion_tokens = getattr(usage, "completion_tokens", None)
            total_tokens = getattr(usage, "total_tokens", None)
            if prompt_tokens is not None and completion_tokens is not None:
                result["usage_details"] = {
                    "input": int(prompt_tokens),
                    "output": int(completion_tokens),
                    "total": int(total_tokens)
                    if total_tokens is not None
                    else int(prompt_tokens) + int(completion_tokens),
                }

        return result

    return async_wrapper


def supports_caching(model_name: str) -> bool:
    """
    Check if a model supports caching (Google VertexAI models only).

    Args:
        model_name: The model name to check

    Returns:
        True if caching is supported, False otherwise
    """
    # Handle None or empty model names safely
    if not model_name:
        return False

    # Only Google VertexAI models support caching
    google_prefixes = ["gemini-", "models/gemini-"]
    return any(model_name.startswith(prefix) for prefix in google_prefixes)
