"""
OpenAI integration for the LLM orchestrator.
Handles model listing and uses LiteLLM for execution.
"""

import os
from typing import List

from openai import OpenAI


def get_openai_models() -> List[str]:
    """
    Get list of available OpenAI models.

    Returns:
        List of model IDs, or empty list if API call fails
    """
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            print("Warning: OPENAI_API_KEY not found in environment")
            return []

        client = OpenAI(api_key=api_key)
        models = client.models.list()

        # Filter to commonly used chat models for simplicity
        chat_models = []
        for model in models.data:
            model_id = model.id
            # Include GPT models that are commonly used for chat
            if any(prefix in model_id for prefix in ["gpt-4", "gpt-5"]):
                chat_models.append(model_id)

        # Sort models with newer/better ones first
        chat_models.sort(
            key=lambda x: (
                "gpt-5" not in x,  # o3 models first
                "gpt-4" not in x,  # then gpt-4 models
                x,  # then alphabetically
            )
        )

        print(f"Found {len(chat_models)} OpenAI chat models")
        return chat_models

    except Exception as e:
        print(f"Error fetching OpenAI models: {e}")
        return []
