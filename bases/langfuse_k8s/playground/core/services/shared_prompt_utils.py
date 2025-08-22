"""
Shared utilities for prompt preparation and execution.
Eliminates code duplication between prompt_service and dataset_service.
"""

import traceback
from typing import Any, Dict, List, Optional, Tuple

from langfuse_k8s.langfuse.core import (
    create_prompt_version_if_updated,
)


def prepare_prompt_config(
    model_config: Dict[str, Any],
    schema_items: List[Dict[str, str]],
    user_email: str,
    cached_doc: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Prepare prompt configuration from various inputs.
    
    Returns:
        prompt_config dictionary
    """
    # Prepare schemas
    schemas = {
        item["key"]: item["value"] for item in schema_items if item["key"]
    }
    
    prompt_config = {
        "model": model_config["model"],
        "provider": model_config["provider"],
        "parameters": {
            "temperature": model_config["temperature"],
            "max_output_tokens": model_config["max_tokens"],
        },
        "schemas": schemas,
        "updated_by": user_email,
        "cached_content": cached_doc,
    }
    
    return prompt_config


def prepare_chat_and_text_prompts(
    prompt_type: str, 
    messages: List[Dict[str, str]]
) -> Tuple[List[Dict[str, str]], str]:
    """
    Convert messages to chat_prompt and text_prompt formats.
    
    Returns:
        Tuple of (chat_prompt, text_prompt)
    """
    if prompt_type == "chat":
        chat_prompt = [
            {"role": msg["role"], "content": msg["content"]}
            for msg in messages
            if msg["content"].strip()
        ]
        text_prompt = ""
    else:
        # Text prompt
        chat_prompt = []
        text_prompt = messages[0]["content"] if messages else ""
    
    return chat_prompt, text_prompt




def prepare_session_info(user_email: str, session_id: str) -> Dict[str, str]:
    """
    Prepare session information for Langfuse tracing.
    
    Returns:
        Session info dictionary
    """
    return {
        "user_email": user_email,
        "session_id": session_id,
    }


def create_or_update_prompt(
    langfuse_client,
    prompt_name: str,
    prompt_type: str,
    messages: List[Dict[str, str]],
    schema_items: List[Dict[str, str]],
    model_config: Dict[str, Any],
    user_email: str,
    cached_doc: Optional[str] = None,
):
    """
    Common function to create or update a prompt with all configuration.
    
    Args:
        langfuse_client: Already initialized Langfuse client
        prompt_name: Name of the prompt
        prompt_type: Type of prompt ("chat" or "text")
        messages: List of message dictionaries
        schema_items: List of schema item dictionaries
        model_config: Model configuration dictionary
        user_email: User email for tracking
        cached_doc: Optional cached document reference
    
    Returns:
        Tuple of (prompt, prompt_config) or (None, None, error_message)
    """
    try:
        # Prepare prompt configuration
        prompt_config = prepare_prompt_config(
            model_config, schema_items, user_email, cached_doc
        )
        
        # Prepare chat and text prompts
        chat_prompt, text_prompt = prepare_chat_and_text_prompts(prompt_type, messages)
        
        # Create/update prompt version
        prompt = create_prompt_version_if_updated(
            langfuse_client, prompt_name, text_prompt, chat_prompt, prompt_config
        )
        
        return prompt, prompt_config, None
        
    except Exception as e:
        traceback.print_exc()
        return None, None, str(e)