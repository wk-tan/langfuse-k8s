"""
Project Service for Pulsifi Prompt Lab.
Handles project loading and Langfuse client management for NiceGUI interface.
"""

from langfuse_k8s.langfuse.client import get_langfuse_client
from langfuse_k8s.langfuse.core import list_datasets, list_prompts
from langfuse_k8s.settings.core import PromptPlaygroundSettings

settings = PromptPlaygroundSettings()  # pyright: ignore


def load_prompts_for_project(project_name: str) -> dict:
    """
    Load available prompts for the selected project.

    Args:
        project_name: The name of the project to load prompts for

    Returns:
        Dictionary mapping prompt names to display names
    """
    if not project_name:
        return {}

    try:
        project_config = settings.get_langfuse_config()[project_name]
        prompts = list_prompts(
            project_config["host"],
            project_config["public_key"],
            project_config["secret_key"],
        )

        # Sort prompts alphabetically (case-insensitive)
        sorted_prompts = sorted(prompts, key=str.lower)

        # Return as dict for NiceGUI select options
        return {prompt: prompt for prompt in sorted_prompts}
    except Exception as e:
        print(f"Error loading prompts for project {project_name}: {e}")
        return {}


def load_datasets_for_project(project_name: str) -> dict:
    """
    Load available datasets for the selected project.

    Args:
        project_name: The name of the project to load datasets for

    Returns:
        Dictionary mapping dataset names to display names
    """
    if not project_name:
        return {}

    try:
        project_config = settings.get_langfuse_config()[project_name]
        datasets = list_datasets(
            project_config["host"],
            project_config["public_key"],
            project_config["secret_key"],
        )

        # Return as dict for NiceGUI select options
        return {dataset: dataset for dataset in datasets}
    except Exception as e:
        print(f"Error loading datasets for project {project_name}: {e}")
        return {}


def get_project_config(project_name: str) -> dict:
    """
    Get the configuration for a specific project.

    Args:
        project_name: The name of the project

    Returns:
        Project configuration dictionary
    """
    if not project_name:
        return {}

    try:
        return settings.get_langfuse_config().get(project_name, {})
    except Exception as e:
        print(f"Error getting config for project {project_name}: {e}")
        return {}


def get_langfuse_client_for_project(project_name: str):
    """
    Get a Langfuse client instance for the specified project.

    Args:
        project_name: The name of the project

    Returns:
        Langfuse client instance or None if error
    """
    if not project_name:
        return None

    try:
        project_config = get_project_config(project_name)
        if not project_config:
            return None

        return get_langfuse_client(project_name, project_config)
    except Exception as e:
        print(f"Error getting Langfuse client for project {project_name}: {e}")
        return None
