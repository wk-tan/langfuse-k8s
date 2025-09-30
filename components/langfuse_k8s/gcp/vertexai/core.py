from google import genai
from google.genai import types

# Create sync client for backwards compatibility (if needed)
client = genai.Client(vertexai=True, location="us-central1")

# Create and maintain async client for async operations
async_client = genai.Client(vertexai=True, location="us-central1").aio


MODEL_PRICING = {
    "gemini-2.5-flash-preview-05-20": {
        "flat": {
            "input": 0.15 / 1_000_000,  # text/image/video
            # "input_audio": 1.00 / 1_000_000,  # audio
            "output": 0.60 / 1_000_000,  # non-thinking
            # "output_thinking": 3.50 / 1_000_000,  # thinking tokens
        },
    },
    "gemini-2.5-pro-preview-05-06": {
        "low": {"input": 1.25 / 1_000_000, "output": 10.00 / 1_000_000},
        "high": {"input": 2.50 / 1_000_000, "output": 15.00 / 1_000_000},
        "threshold": 200_000,
    },
    "gemini-2.0-flash-001": {
        "flat": {
            "input": 0.10 / 1_000_000,  # text/image/video
            # "input_audio": 0.70 / 1_000_000,  # audio
            "output": 0.40 / 1_000_000,
        },
    },
    "gemini-2.0-flash-lite": {
        "flat": {"input": 0.075 / 1_000_000, "output": 0.30 / 1_000_000},
    },
    "gemini-1.5-flash-002": {
        "low": {"input": 0.075 / 1_000_000, "output": 0.30 / 1_000_000},
        "high": {"input": 0.15 / 1_000_000, "output": 0.60 / 1_000_000},
        "threshold": 128_000,
    },
    "gemini-1.5-pro-002": {
        "low": {"input": 1.25 / 1_000_000, "output": 5.00 / 1_000_000},
        "high": {"input": 2.50 / 1_000_000, "output": 10.00 / 1_000_000},
        "threshold": 128_000,
    },
}


def calculate_vertexai_response_cost(response, model):
    pricing = MODEL_PRICING.get(model, {})

    usage_details = {}
    cost_details = {}
    if response.usage_metadata:
        input_token = int(response.usage_metadata.prompt_token_count)
        output_token = int(response.usage_metadata.candidates_token_count)
        total_token = int(response.usage_metadata.total_token_count)

        if "threshold" in pricing:
            tier = "low" if total_token <= pricing["threshold"] else "high"
            input_cost = input_token * pricing[tier]["input"]
            output_cost = output_token * pricing[tier]["output"]
        elif "flat" in pricing:
            input_cost = input_token * pricing["flat"]["input"]
            output_cost = output_token * pricing["flat"]["output"]
        else:
            input_cost = 0
            output_cost = 0

        usage_details = dict(
            input=input_token,
            output=output_token,
            total=total_token,
        )
        cost_details = dict(input=input_cost, output=output_cost)

    return usage_details, cost_details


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

            usage_details, cost_details = calculate_vertexai_response_cost(
                response, prompt_config["model"]
            )

            return response.text, usage_details, cost_details

        except Exception as e:
            print(f"Error in VertexAI async generation: {e}")
            raise  # Re-raise the exception so it can be handled upstream

    return async_wrapper
