"""
ModelSettings component for prompt playground.
Handles model provider, model selection, temperature, and max tokens configuration.
"""

from typing import Any, Callable, Dict, List, Optional, Tuple

from langfuse_k8s.openai.core import get_openai_models
from langfuse_k8s.settings.core import PromptPlaygroundSettings
from nicegui import ui

settings = PromptPlaygroundSettings()  # pyright: ignore
# Cache for model choices to avoid repeated API calls
_OPENAI_MODELS_CACHE: List[Tuple[str, str]] = []
_CACHE_LOADED = False


# Generate model choices separated by provider
def get_google_model_choices() -> List[Tuple[str, str]]:
    """Get Google VertexAI model choices."""
    return [(i.replace("-", " ").title(), i) for i in settings.GOOGLE_MODELS]


def get_openai_model_choices() -> List[Tuple[str, str]]:
    """Get OpenAI model choices with caching to avoid repeated API calls."""
    global _OPENAI_MODELS_CACHE, _CACHE_LOADED

    if not _CACHE_LOADED:
        try:
            openai_models = get_openai_models()
            _OPENAI_MODELS_CACHE = [
                (model.replace("-", " ").title(), model) for model in openai_models
            ]
            _CACHE_LOADED = True
            print(f"Cached {len(_OPENAI_MODELS_CACHE)} OpenAI models")
        except Exception as e:
            print(f"Warning: Could not load OpenAI models: {e}")
            _OPENAI_MODELS_CACHE = []
            _CACHE_LOADED = True  # Don't retry on every call

    return _OPENAI_MODELS_CACHE


def get_anthropic_model_choices() -> List[Tuple[str, str]]:
    """Get Anthropic model choices (served via LiteLLM)."""
    # Strip the "anthropic/" prefix for display only; keep it in the value so
    # LiteLLM routes to the Anthropic provider.
    return [
        (i.removeprefix("anthropic/").replace("-", " ").title(), i)
        for i in settings.ANTHROPIC_MODELS
    ]


def get_models_for_provider(provider: str) -> List[Tuple[str, str]]:
    """Get model choices for a specific provider."""
    if provider == "Google":
        return get_google_model_choices()
    elif provider == "OpenAI":
        return get_openai_model_choices()
    elif provider == "Anthropic":
        return get_anthropic_model_choices()
    else:
        return []


class ModelSettings:
    """Component for managing LLM model configuration settings."""

    def __init__(
        self, on_settings_change: Optional[Callable[[Dict[str, Any]], None]] = None
    ):
        """
        Initialize ModelSettings component.

        Args:
            on_settings_change: Callback function called when any setting changes.
                               Receives the complete model config as parameter.
        """
        # Model configuration state
        self.current_provider = "Google"
        self.current_model = "gemini-2.5-flash"
        self.current_temperature = 1.0
        self.current_max_tokens = 2048

        # Callback for notifying parent when settings change
        self.on_settings_change = on_settings_change

        # UI elements - will be populated when build_ui is called
        self.provider_select: Optional[ui.select] = None
        self.model_select: Optional[ui.select] = None
        self.temperature_slider: Optional[ui.slider] = None
        self.max_tokens_slider: Optional[ui.slider] = None
        self.temperature_label: Optional[ui.label] = None
        self.max_tokens_label: Optional[ui.label] = None

    def _update_model_options_for_provider(self, provider: str):
        """Update model dropdown options based on selected provider."""
        if self.model_select:
            # Get models for the selected provider
            model_choices = get_models_for_provider(provider)
            model_options = {choice[1]: choice[0] for choice in model_choices}

            # Update the model dropdown options
            self.model_select.options = model_options

            # Set a default model for the provider if current model is not available
            if model_choices and self.current_model not in model_options:
                self.current_model = model_choices[0][1]  # Use first model as default
                self.model_select.value = self.current_model
                print(
                    f"DEBUG: Model auto-selected to {self.current_model} for provider {provider}"
                )

            # Only call update once at the end
            self.model_select.update()

    def get_config(self) -> Dict[str, Any]:
        """Get the current model configuration."""
        return {
            "provider": self.current_provider,
            "model": self.current_model,
            "temperature": self.current_temperature,
            "max_tokens": self.current_max_tokens,
        }

    def update_config(self, config: Dict[str, Any]):
        """Update model configuration from external source (e.g., loaded prompt)."""
        self.current_provider = config.get("provider", "Google")
        self.current_model = config.get("model", "gemini-2.5-flash")
        self.current_temperature = config.get("parameters", {}).get("temperature", 1.0)
        self.current_max_tokens = config.get("parameters", {}).get(
            "max_output_tokens", 2048
        )

        # Update model options for the new provider first
        if self.model_select:
            self._update_model_options_for_provider(self.current_provider)

        # Update UI elements if they exist
        self._sync_ui_with_state()

    def _sync_ui_with_state(self):
        """Synchronize UI elements with current state."""
        try:
            if self.provider_select is not None:
                self.provider_select.value = self.current_provider
        except (AttributeError, RuntimeError):
            pass  # UI element not created yet or deleted

        try:
            if self.model_select is not None:
                self.model_select.value = self.current_model
        except (AttributeError, RuntimeError):
            pass  # UI element not created yet or deleted

        try:
            if self.temperature_slider is not None:
                self.temperature_slider.value = self.current_temperature
        except (AttributeError, RuntimeError):
            pass

        try:
            if self.max_tokens_slider is not None:
                self.max_tokens_slider.value = self.current_max_tokens
        except (AttributeError, RuntimeError):
            pass

        try:
            if self.temperature_label is not None:
                self.temperature_label.set_text(
                    f"Temperature: {self.current_temperature:.1f}"
                )
        except (AttributeError, RuntimeError):
            pass

        try:
            if self.max_tokens_label is not None:
                self.max_tokens_label.set_text(
                    f"Max Tokens: {int(self.current_max_tokens)}"
                )
        except (AttributeError, RuntimeError):
            pass

    def _notify_change(self):
        """Notify parent component of configuration changes."""
        print(
            f"DEBUG: ModelSettings._notify_change() called - Provider: {self.current_provider}, Model: {self.current_model}"
        )
        if self.on_settings_change:
            self.on_settings_change(self.get_config())

    def build_ui(self):
        """Build the model settings UI panel."""
        # Row 1: Provider and Model side by side
        with ui.row().classes("w-full gap-4 mb-4"):
            self.provider_select = ui.select(
                ["Google", "OpenAI", "Anthropic"],
                value=self.current_provider,
                label="Provider",
            ).classes("flex-1")

            def on_provider_change(e):
                new_provider = e.value
                if new_provider and new_provider != self.current_provider:
                    print(
                        f"DEBUG: Provider changed from {self.current_provider} to {new_provider}"
                    )
                    self.current_provider = new_provider
                    # Update model options when provider changes
                    self._update_model_options_for_provider(new_provider)
                    self._notify_change()
                else:
                    print(
                        f"DEBUG: Provider change ignored - same provider or None: {new_provider}"
                    )

            self.provider_select.on_value_change(on_provider_change)

            # Initialize model dropdown with current provider's models
            initial_model_choices = get_models_for_provider(self.current_provider)
            initial_model_options = {
                choice[1]: choice[0] for choice in initial_model_choices
            }

            self.model_select = ui.select(
                initial_model_options,
                value=self.current_model,
                label="Model",
            ).classes("flex-1")

            def on_model_change(e):
                new_model = e.value
                if new_model and new_model != self.current_model:
                    print(
                        f"DEBUG: Model changed from {self.current_model} to {new_model}"
                    )
                    self.current_model = new_model
                    self._notify_change()
                else:
                    print(
                        f"DEBUG: Model change ignored - same model or None: {new_model}"
                    )

            self.model_select.on_value_change(on_model_change)

        # Row 2: Temperature and Max Tokens side by side
        with ui.row().classes("w-full gap-4"):
            # Temperature slider with title and value
            with ui.column().classes("flex-1"):
                self.temperature_label = ui.label(
                    f"Temperature: {self.current_temperature:.1f}"
                ).classes("mb-2 font-medium")
                self.temperature_slider = ui.slider(
                    min=0.0, max=2.0, value=self.current_temperature, step=0.1
                ).classes("w-full")

                def on_temperature_change(e):
                    self.current_temperature = e.value
                    if self.temperature_label:
                        self.temperature_label.set_text(f"Temperature: {e.value:.1f}")
                    self._notify_change()

                self.temperature_slider.on_value_change(on_temperature_change)

            # Max Tokens slider with title and value
            with ui.column().classes("flex-1"):
                self.max_tokens_label = ui.label(
                    f"Max Tokens: {int(self.current_max_tokens)}"
                ).classes("mb-2 font-medium")
                self.max_tokens_slider = ui.slider(
                    min=1, max=8192, value=self.current_max_tokens, step=1
                ).classes("w-full")

                def on_max_tokens_change(e):
                    self.current_max_tokens = e.value
                    if self.max_tokens_label:
                        self.max_tokens_label.set_text(f"Max Tokens: {int(e.value)}")
                    self._notify_change()

                self.max_tokens_slider.on_value_change(on_max_tokens_change)
