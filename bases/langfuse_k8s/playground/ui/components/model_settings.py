"""
ModelSettings component for prompt playground.
Handles model provider, model selection, temperature, and max tokens configuration.
"""

from typing import Any, Callable, Dict, Optional

from langfuse_k8s.gcp.vertexai.core import MODEL_PRICING
from nicegui import ui

# Generate model choices from available models
MODEL_CHOICES = [(i.replace("-", " ").title(), i) for i in MODEL_PRICING.keys()]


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
        self.current_model = "gemini-1.5-flash-002"
        self.current_temperature = 1.0
        self.current_max_tokens = 2048

        # Callback for notifying parent when settings change
        self.on_settings_change = on_settings_change

        # UI elements - will be populated when build_ui is called
        self.model_select: Optional[ui.select] = None
        self.temperature_slider: Optional[ui.slider] = None
        self.max_tokens_slider: Optional[ui.slider] = None
        self.temperature_label: Optional[ui.label] = None
        self.max_tokens_label: Optional[ui.label] = None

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
        self.current_model = config.get("model", "gemini-1.5-flash-002")
        self.current_temperature = config.get("parameters", {}).get("temperature", 1.0)
        self.current_max_tokens = config.get("parameters", {}).get(
            "max_output_tokens", 2048
        )

        # Update UI elements if they exist
        self._sync_ui_with_state()

    def _sync_ui_with_state(self):
        """Synchronize UI elements with current state."""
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
        if self.on_settings_change:
            self.on_settings_change(self.get_config())

    def build_ui(self):
        """Build the model settings UI panel."""
        # Row 1: Provider and Model side by side
        with ui.row().classes("w-full gap-4 mb-4"):
            provider_select = ui.select(
                ["Google", "OpenAI", "Anthropic"],
                value=self.current_provider,
                label="Provider",
            ).classes("flex-1")

            def on_provider_change(e):
                self.current_provider = e.value
                self._notify_change()

            provider_select.on_value_change(on_provider_change)

            self.model_select = ui.select(
                {choice[1]: choice[0] for choice in MODEL_CHOICES},
                value=self.current_model,
                label="Model",
            ).classes("flex-1")

            def on_model_change(e):
                self.current_model = e.value
                self._notify_change()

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
