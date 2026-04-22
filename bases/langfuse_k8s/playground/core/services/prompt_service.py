"""
Prompt Service for Pulsifi Prompt Lab.
Handles prompt loading, compilation, and execution for NiceGUI interface.
"""

import traceback
from typing import Any, Dict, List, Optional, Tuple

from langfuse.model import TextPromptClient
from langfuse_k8s.playground.core.services.project_service import (
    get_langfuse_client_for_project,
)
from langfuse_k8s.playground.core.services.shared_prompt_utils import (
    create_or_update_prompt,
    prepare_session_info,
)
from langfuse_k8s.playground.core.utils.common import (
    reformat_to_pretty_markdown,
    run_llm_wrapper,
)


def load_prompt_content(project_name: str, prompt_name: str) -> Dict[str, Any]:
    """
    Load prompt content and configuration from Langfuse.

    Args:
        project_name: Name of the project
        prompt_name: Name of the prompt to load

    Returns:
        Dictionary containing prompt data, config, and metadata
    """
    if not project_name or not prompt_name:
        return {"error": "Project and prompt name are required"}

    try:
        langfuse_client = get_langfuse_client_for_project(project_name)
        if not langfuse_client:
            return {
                "error": f"Could not get Langfuse client for project: {project_name}"
            }

        prompt = langfuse_client.get_prompt(
            prompt_name, label="latest", cache_ttl_seconds=0
        )

        prompt_data = prompt.prompt
        prompt_config = prompt.config

        # Extract variables from prompt content
        variables = prompt.variables

        result = {
            "prompt_data": prompt_data,
            "prompt_config": prompt_config,
            "prompt_type": "text" if isinstance(prompt, TextPromptClient) else "chat",
            "variables": variables,
            "schemas": prompt_config.get("schemas", {}),
        }

        return result

    except Exception as e:
        traceback.print_exc()
        return {"error": f"Error loading prompt '{prompt_name}': {str(e)}"}


async def run_prompt(
    project_name: str,
    prompt_name: str,
    prompt_type: str,
    messages: List[Dict[str, str]],
    variables: Dict[str, str],
    schema_items: List[Dict[str, str]],
    upstream_items: List[Dict[str, str]],
    model_config: Dict[str, Any],
    cached_doc: Optional[str] = None,
    user_email: str = "playground_user",
    session_id: str = "playground_session",
) -> Tuple[str, Optional[str]]:
    """
    Execute the prompt with the provided configuration.

    Returns:
        Tuple of (result, error_message)
    """
    try:
        if not project_name:
            raise ValueError("No project selected")

        # Get Langfuse client
        langfuse_client = get_langfuse_client_for_project(project_name)
        if not langfuse_client:
            raise ValueError(
                f"Could not get Langfuse client for project: {project_name}"
            )

        # Use shared function to create/update prompt and get all needed components
        prompt, prompt_config, error = create_or_update_prompt(
            langfuse_client=langfuse_client,
            prompt_name=prompt_name,
            prompt_type=prompt_type,
            messages=messages,
            schema_items=schema_items,
            model_config=model_config,
            user_email=user_email,
            cached_doc=cached_doc,
        )

        if error or not prompt or not prompt_config:
            raise ValueError(error)

        # Use variables as-is (no upstream processing needed)
        all_variables = variables

        # Validate all variables have values
        for key, value in all_variables.items():
            if key and not value:
                raise ValueError(f"Missing value for variable '{key}'")

        # Prepare session info
        session_info = prepare_session_info(user_email, session_id)

        # Run LLM
        cached_content = cached_doc if cached_doc else None
        with langfuse_client.start_as_current_observation(
            as_type="span",
            name="playground-llm-run",
        ) as root_span:
            output = await run_llm_wrapper(
                langfuse_client,
                root_span,
                prompt,
                all_variables,
                session_info=session_info,
                cached_content=cached_content,
            )
        langfuse_client.flush()

        # Format output if schemas are defined
        schemas = prompt_config.get("schemas", {})
        if schemas:
            try:
                output = reformat_to_pretty_markdown(output)
            except Exception as e:
                print(f"Error formatting output: {e}")

        return output, None

    except Exception as e:
        traceback.print_exc()
        return "", str(e)
