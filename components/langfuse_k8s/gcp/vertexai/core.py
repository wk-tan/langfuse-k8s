from google import genai
from google.genai import types

# Create sync client for backwards compatibility (if needed)
client = genai.Client(vertexai=True, location="us-central1")

# Create and maintain async client for async operations
async_client = genai.Client(vertexai=True, location="us-central1").aio

# Model pricing for models with tiered pricing that Langfuse cannot handle
MODEL_PRICING = {
    "gemini-2.5-pro": {
        "low": {"input": 1.25 / 1_000_000, "output": 10.00 / 1_000_000},
        "high": {"input": 2.50 / 1_000_000, "output": 15.00 / 1_000_000},
        "threshold": 200_000,
    },
}


def extract_usage_details(response) -> dict:
    """
    Extract usage details from VertexAI response for Langfuse tracking.

    Langfuse doesn't automatically track usage for Gemini models, so we need to
    explicitly provide token counts.

    Args:
        response: VertexAI GenerateContent response

    Returns:
        Dictionary with usage details (input, output, total tokens)
    """
    usage_details = {}

    if response.usage_metadata:
        input_token = int(response.usage_metadata.prompt_token_count)
        output_token = int(response.usage_metadata.candidates_token_count)
        total_token = int(response.usage_metadata.total_token_count)

        usage_details = {
            "input": input_token,
            "output": output_token,
            "total": total_token,
        }

    return usage_details


def calculate_cost_details(response, model: str) -> dict:
    """
    Calculate cost details for models with tiered pricing.

    Only calculates cost for models in MODEL_PRICING (models with tiered pricing
    that Langfuse cannot handle automatically).

    Args:
        response: VertexAI GenerateContent response
        model: Model name

    Returns:
        Dictionary with cost details (input, output costs) or empty dict
    """
    cost_details = {}

    # Only calculate for models with tiered pricing
    if model not in MODEL_PRICING:
        return cost_details

    pricing = MODEL_PRICING[model]

    if response.usage_metadata:
        input_token = int(response.usage_metadata.prompt_token_count)
        output_token = int(response.usage_metadata.candidates_token_count)
        total_token = int(response.usage_metadata.total_token_count)

        # Calculate based on tier
        if "threshold" in pricing:
            tier = "low" if total_token <= pricing["threshold"] else "high"
            input_cost = input_token * pricing[tier]["input"]
            output_cost = output_token * pricing[tier]["output"]

            cost_details = {"input": input_cost, "output": output_cost}

    return cost_details


def run_vertexai_llm(cache_name: str | None):
    async def async_wrapper(formatted_prompt, prompt_config: dict):
        # Handle different prompt formats
        if isinstance(formatted_prompt, list):
            # Chat format - convert to proper types.Content format
            system_instructions = []  # Collect all system messages
            contents = []

            for msg in formatted_prompt:
                if msg.get("role") == "system":
                    # Collect system messages for concatenation
                    system_content = msg.get("content", "").strip()
                    if system_content:
                        system_instructions.append(system_content)
                else:
                    # Convert to proper types.Content structure
                    content = types.Content(
                        role=msg.get("role", "user"),
                        parts=[types.Part(text=msg.get("content", ""))],
                    )
                    contents.append(content)

            # Concatenate all system instructions
            system_instruction = (
                "\n\n".join(system_instructions) if system_instructions else None
            )

        else:
            # Text format - convert to types.Content
            content_text = formatted_prompt
            system_instruction = None

            contents = [
                types.Content(role="user", parts=[types.Part(text=content_text)])
            ]

        # Build config with proper parameters
        config_params = {
            "max_output_tokens": prompt_config["parameters"]["max_output_tokens"],
            "temperature": prompt_config["parameters"]["temperature"],
        }

        # Add system_instruction if present
        if system_instruction:
            config_params["system_instruction"] = system_instruction

        # Add cached_content if present
        if cache_name:
            config_params["cached_content"] = cache_name

        # Add JSON Schema configuration if present
        if prompt_config.get("schemas"):
            json_schema = prompt_config.get("schemas")
            # Set response format for structured output (VertexAI format)
            config_params["response_mime_type"] = "application/json"
            config_params["response_schema"] = json_schema

        try:
            # Use the pre-initialized async client
            response = await async_client.models.generate_content(
                model=prompt_config["model"],
                contents=contents,
                config=types.GenerateContentConfig(**config_params),
            )

            # Extract usage details for Langfuse (Gemini models need explicit usage tracking)
            usage_details = extract_usage_details(response)

            # Calculate cost for models with tiered pricing (Langfuse can't handle these)
            cost_details = calculate_cost_details(response, prompt_config["model"])

            result = {"result": response.text, "usage_details": usage_details}

            # Only include cost_details if calculated (i.e., for tiered pricing models)
            if cost_details:
                result["cost_details"] = cost_details

            return result

        except Exception as e:
            print(f"Error in VertexAI async generation: {e}")
            raise  # Re-raise the exception so it can be handled upstream

    return async_wrapper
