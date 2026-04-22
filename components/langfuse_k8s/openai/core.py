"""
OpenAI integration for the LLM orchestrator.
Handles model listing and uses LiteLLM for execution.
"""

import os
import re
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

        # Keep only non-reasoning chat models: gpt-4.1+ and gpt-5+.
        # Exclude reasoning models (o1/o3/o4), legacy 4.x (gpt-4, gpt-4-turbo,
        # gpt-4o*), and non-chat variants (realtime/audio/search/transcribe/tts/
        # image/embedding/moderation) and dated snapshots (e.g. gpt-4.1-2025-04-14).
        allowed_prefixes = ("gpt-4.1", "gpt-5")
        excluded_substrings = (
            "realtime",
            "audio",
            "search",
            "transcribe",
            "tts",
            "image",
            "embedding",
            "moderation",
            "preview",
            "chat",
        )

        def _is_dated_snapshot(model_id: str) -> bool:
            # e.g. gpt-4.1-2025-04-14 — drop in favour of the rolling alias gpt-4.1
            return bool(re.search(r"-\d{4}-\d{2}-\d{2}$", model_id))

        chat_models = []
        for model in models.data:
            model_id = model.id
            if not model_id.startswith(allowed_prefixes):
                continue
            if any(token in model_id for token in excluded_substrings):
                continue
            if _is_dated_snapshot(model_id):
                continue
            chat_models.append(model_id)

        # Sort: gpt-5 family first, then gpt-4.1, then alphabetical within each.
        chat_models.sort(
            key=lambda x: (
                not x.startswith("gpt-5"),
                not x.startswith("gpt-4.1"),
                x,
            )
        )

        print(f"Found {len(chat_models)} OpenAI chat models")
        return chat_models

    except Exception as e:
        print(f"Error fetching OpenAI models: {e}")
        return []
