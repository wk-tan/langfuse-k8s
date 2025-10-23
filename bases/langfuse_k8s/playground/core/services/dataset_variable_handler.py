"""
Dataset Variable Handler for Dataset Generator wizard.

Handles variable mapping and validation including:
- Variable name formatting and validation
- Variable mapping management
- Reset functionality
"""

from nicegui import ui


class DatasetVariableHandler:
    """Handles variable mapping and validation for dataset generator."""

    def __init__(self, wizard):
        """Initialize with reference to parent wizard."""
        self.wizard = wizard

    def reset_variable_names(self):
        """Reset all variable mappings."""
        self.wizard.variable_mappings.clear()
        self.wizard.rebuild_ui()

    def validate_and_format_variables(self) -> bool:
        """Validate and format variable names when leaving step 4."""
        errors = []
        formatted_mappings = {}

        # Validate group name if grouping is enabled
        if self.wizard.group_variables_enabled:
            if self.wizard.group_name_input:
                group_raw_value = self.wizard.group_name_input.value.strip()

                # Check if empty
                if not group_raw_value:
                    errors.append("Group name cannot be empty when grouping is enabled")
                # Check if starts with a letter
                elif not group_raw_value[0].isalpha():
                    errors.append(
                        f"Group name '{group_raw_value}' must start with a letter"
                    )
                else:
                    # Format and store the group name
                    formatted_group_name = self.format_variable_name_strict(
                        group_raw_value
                    )
                    self.wizard.group_variable_name = formatted_group_name
                    self.wizard.group_name_input.set_value(formatted_group_name)

        # Get current values from input fields
        for prompt in self.wizard.selected_prompts:
            if prompt in self.wizard.mapping_inputs:
                raw_value = self.wizard.mapping_inputs[prompt].value.strip()

                # Check if empty
                if not raw_value:
                    errors.append(f"Variable name for '{prompt}' cannot be empty")
                    continue

                # Check if starts with a letter
                if not raw_value[0].isalpha():
                    errors.append(
                        f"Variable name '{raw_value}' must start with a letter"
                    )
                    continue

                # Format the variable name
                formatted_value = self.format_variable_name_strict(raw_value)
                formatted_mappings[prompt] = formatted_value

        # If there are errors, show them and stay on page
        if errors:
            error_message = "\\n".join(errors)
            ui.notify(
                f"Please fix the following issues:\\n{error_message}", type="negative"
            )
            return False

        # All valid - update the mappings and update the input fields with formatted values
        for prompt, formatted_value in formatted_mappings.items():
            self.wizard.variable_mappings[prompt] = formatted_value
            if prompt in self.wizard.mapping_inputs:
                self.wizard.mapping_inputs[prompt].set_value(formatted_value)

        ui.notify(
            "Variable names validated and formatted successfully!", type="positive"
        )
        return True

    def format_variable_name_strict(self, value: str) -> str:
        """Format variable name to be valid: lowercase, underscores, starts with letter."""
        if not value:
            return ""

        # Convert to lowercase and replace hyphens/spaces with underscores
        formatted = value.lower().replace("-", "_").replace(" ", "_")

        # Remove any non-alphanumeric characters except underscores
        formatted = "".join(c for c in formatted if c.isalnum() or c == "_")

        # Remove consecutive underscores
        while "__" in formatted:
            formatted = formatted.replace("__", "_")

        # Remove leading/trailing underscores
        formatted = formatted.strip("_")

        return formatted
