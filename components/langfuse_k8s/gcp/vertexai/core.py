import vertexai
from vertexai.generative_models import GenerativeModel

# credentials = service_account.Credentials.from_service_account_file(
#     "/Users/huijia/Documents/Service_Accounts/data-test-warehouse-huijia.json"
# )


vertexai.init(
    location="us-central1",
    # location="asia-southeast1",  # , credentials=credentials
)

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
    "gemini-2.0-flash": {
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


def run_vertexai_llm(formatted_prompt, prompt_config: dict):
    # Run vertex_ai model
    model = GenerativeModel(prompt_config["model"])
    if prompt_config.get("schemas"):
        json_schema = prompt_config.get("schemas")
        output_instruction = (
            f"Ensure that your output strictly follows this JSON schema: {json_schema}."
        )
        final_formatted_prompt = f"{formatted_prompt} {output_instruction}"
        response = model.generate_content(
            final_formatted_prompt, generation_config=prompt_config["parameters"]
        )
    else:
        final_formatted_prompt = formatted_prompt
        response = model.generate_content(
            formatted_prompt, generation_config=prompt_config["parameters"]
        )

    print(
        f"Submitted formatted prompt: {final_formatted_prompt}\n with config {prompt_config}"
    )

    usage_details, cost_details = calculate_vertexai_response_cost(
        response, prompt_config["model"]
    )

    return response.text, usage_details, cost_details
