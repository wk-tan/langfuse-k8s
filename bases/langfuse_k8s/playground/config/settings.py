"""
Application settings for Pulsifi Prompt Lab.
Centralizes all configuration management.
"""

from langfuse_k8s.settings.core import CAGSettings, PromptPlaygroundSettings

# Load settings instances
app_settings = PromptPlaygroundSettings()  # pyright: ignore
cache_settings = CAGSettings()  # pyright: ignore

# Application constants
APP_NAME = "Pulsifi Prompt Lab"
APP_VERSION = app_settings.VERSION
DEFAULT_PORT = 8081

# UI Configuration
# Export for easy access
__all__ = [
    "app_settings",
    "cache_settings",
    "APP_NAME",
    "APP_VERSION",
    "DEFAULT_PORT",
]
