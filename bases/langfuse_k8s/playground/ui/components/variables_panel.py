"""
VariablesPanel component for prompt playground.
Handles detection and input of template variables in messages.
"""

import re
from typing import Callable, Dict, List, Optional

from nicegui import ui


class VariablesPanel:
    """Component for managing template variables in prompt messages."""

    def __init__(
        self, on_variables_change: Optional[Callable[[Dict[str, str]], None]] = None
    ):
        """
        Initialize VariablesPanel component.

        Args:
            on_variables_change: Callback when variables change, receives variables dict
        """
        # Variables storage - {var_name: user_input_value}
        self.detected_variables: Dict[str, str] = {}

        # Callback for notifying parent when variables change
        self.on_variables_change = on_variables_change

        # UI container
        self.variables_container: Optional[ui.column] = None

    def get_variables(self) -> Dict[str, str]:
        """Get current variables dictionary."""
        return self.detected_variables.copy()

    def set_variables(self, variables: Dict[str, str]):
        """Set variables from external source."""
        self.detected_variables = variables.copy()
        self.rebuild_variables_ui()
        self._notify_change()

    def update_variable(self, var_name: str, value: str):
        """Update a single variable value."""
        self.detected_variables[var_name] = value
        self._notify_change()

    def detect_variables_from_messages(self, messages: List[Dict[str, str]]):
        """
        Extract variables from message content and update the variables panel.

        Args:
            messages: List of message dictionaries with 'content' field
        """
        # Find all variables in message content
        variables_found = set()
        for msg in messages:
            if msg.get("content"):
                pattern = r"\{\{([^}]+)\}\}"
                vars_found = re.findall(pattern, msg["content"])
                for var in vars_found:
                    clean_var = var.strip()
                    # Only include simple variable names (no spaces, expressions)
                    if clean_var and " " not in clean_var:
                        variables_found.add(clean_var)

        # Preserve existing values for variables that still exist
        new_detected = {}
        for var in variables_found:
            new_detected[var] = self.detected_variables.get(var, "")

        self.detected_variables = new_detected
        self.rebuild_variables_ui()
        self._notify_change()

    def clear_variables(self):
        """Clear all variables."""
        self.detected_variables.clear()
        self.rebuild_variables_ui()
        self._notify_change()

    def _notify_change(self):
        """Notify parent component of variable changes."""
        if self.on_variables_change:
            self.on_variables_change(self.detected_variables)

    def rebuild_variables_ui(self):
        """Rebuild the variables UI based on detected variables."""
        if not self.variables_container:
            return

        self.variables_container.clear()
        with self.variables_container:
            if not self.detected_variables:
                ui.label(
                    "No variables detected. Use {{variable_name}} in your messages."
                ).classes("text-gray-400 italic")
            else:
                for var_name, var_value in self.detected_variables.items():
                    with ui.row().classes("w-full gap-2 mb-2"):
                        # Variable name display
                        ui.html(f"<code>{{{{ {var_name} }}}}</code>").classes(
                            "w-42 font-mono text-sm bg-gray-100 p-2 rounded"
                        )

                        # Variable value input
                        value_input = ui.input(
                            value=var_value,
                            placeholder=f"Value for {var_name}",
                        ).classes("flex-1")

                        def on_value_change(e, var=var_name):
                            self.update_variable(var, e.value)

                        value_input.on_value_change(on_value_change)

    def build_ui(self):
        """Build the variables panel UI."""
        ui.markdown("Variables (`{{var}}`) detected in messages appear here.").classes(
            "text-sm text-gray-500 mb-4"
        )

        self.variables_container = ui.column().classes("w-full")
        self.rebuild_variables_ui()  # Initial build

    def validate_variables(self) -> List[str]:
        """
        Validate that all detected variables have values.

        Returns:
            List of variable names that are missing values
        """
        missing_vars = []
        for var_name, var_value in self.detected_variables.items():
            if not var_value.strip():
                missing_vars.append(var_name)
        return missing_vars

    def has_variables(self) -> bool:
        """Check if any variables are detected."""
        return bool(self.detected_variables)

    def get_variable_count(self) -> int:
        """Get the number of detected variables."""
        return len(self.detected_variables)

    def populate_template(self, template: str) -> str:
        """
        Replace variables in a template string with their values.

        Args:
            template: String containing {{variable}} placeholders

        Returns:
            String with variables replaced by their values
        """
        result = template
        for var_name, var_value in self.detected_variables.items():
            result = result.replace(f"{{{{{var_name}}}}}", var_value)
        return result
