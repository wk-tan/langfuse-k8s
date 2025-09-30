from typing import Any, Dict, List, Tuple

from litellm import acompletion
from litellm.cost_calculator import completion_cost
from litellm.litellm_core_utils.get_supported_openai_params import (
    get_supported_openai_params,
)
from litellm.utils import supports_response_schema

# Configure LiteLLM for JSON Schema validation
# litellm.enable_json_schema_validation = True
# litellm.set_verbose = True  # Enable verbose logging for debugging

# Note: Model pricing is now handled by LiteLLM's built-in completion_cost() function
# which uses community-maintained pricing data that's always up-to-date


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


def calculate_litellm_response_cost(
    response,
) -> Tuple[Dict[str, int], Dict[str, float]]:
    """
    Calculate usage and cost details from LiteLLM response using LiteLLM's built-in cost calculation.

    Args:
        response: LiteLLM completion response

    Returns:
        Tuple of (usage_details, cost_details)
    """
    usage_details = {}
    cost_details = {}

    if hasattr(response, "usage") and response.usage:
        # Extract usage details from response
        input_tokens = getattr(response.usage, "prompt_tokens", 0)
        output_tokens = getattr(response.usage, "completion_tokens", 0)
        total_tokens = getattr(
            response.usage, "total_tokens", input_tokens + output_tokens
        )

        usage_details = {
            "input": input_tokens,
            "output": output_tokens,
            "total": total_tokens,
        }

        # Use LiteLLM's built-in cost calculation
        try:
            total_cost = completion_cost(completion_response=response)

            # For compatibility, we'll provide total cost as both input and output
            # since LiteLLM gives us total cost, not breakdown
            cost_details = {
                "input": 0.0,  # LiteLLM doesn't provide breakdown
                "output": float(total_cost),  # Put total cost in output
                "total": float(total_cost),  # Also provide total for clarity
            }

            print(f"LiteLLM cost: ${float(total_cost):.10f}")
        except Exception as e:
            print(f"Error calculating cost with LiteLLM: {e}")
            cost_details = {"input": 0.0, "output": 0.0, "total": 0.0}

    return usage_details, cost_details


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

        # Calculate usage and cost using LiteLLM's built-in cost calculation
        usage_details, cost_details = calculate_litellm_response_cost(response)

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

        return response_text, usage_details, cost_details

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
