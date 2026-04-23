"""
SchemaPanel component for prompt playground.
Handles creation and management of JSON schemas for structured output generation.
"""

from typing import Any, Callable, Dict, List, Optional

from nicegui import ui


class SchemaPanel:
    """Component for managing JSON schemas for structured LLM outputs."""

    def __init__(
        self, on_schema_change: Optional[Callable[[List[Dict[str, str]]], None]] = None
    ):
        """
        Initialize SchemaPanel component.

        Args:
            on_schema_change: Callback when schema changes, receives schema_items list
        """
        # Schema items storage - List of {key, type, description, required, enum_values}
        self.schema_items: List[Dict[str, str]] = []

        # Callback for notifying parent when schema changes
        self.on_schema_change = on_schema_change

        # UI container
        self.schema_container: Optional[ui.column] = None

        # Data type options for GenAI SDK
        self.data_types = ["string", "number", "integer", "boolean", "array", "object"]

    def get_schema_items(self) -> List[Dict[str, str]]:
        """Get current schema items list."""
        return self.schema_items.copy()

    def set_schema_items(self, schema_items: List[Dict[str, str]]):
        """Set schema items from external source."""
        self.schema_items = schema_items.copy()
        self.rebuild_schema_ui()
        self._notify_change()

    def add_schema_field(self):
        """Add a new schema field."""
        new_field = {
            "key": "",
            "type": "string",
            "description": "",
            "required": "true",
            "enum_values": "",
        }
        self.schema_items.append(new_field)
        self.rebuild_schema_ui()
        self._notify_change()

    def remove_schema_field(self, index: int):
        """Remove a schema field by index."""
        if 0 <= index < len(self.schema_items):
            self.schema_items.pop(index)
            self.rebuild_schema_ui()
            self._notify_change()

    def update_schema_field(self, index: int, field: str, value: str):
        """Update a specific field of a schema item."""
        if 0 <= index < len(self.schema_items):
            self.schema_items[index][field] = value
            self._notify_change()

    def build_json_schema(self) -> Dict[str, Any]:
        """
        Convert schema items to JSON Schema format (compatible with GenAI, OpenAI, LiteLLM).

        Returns:
            Dictionary in JSON Schema format
        """
        if not self.schema_items:
            return {}

        # Filter out empty schema items
        valid_items = [
            item for item in self.schema_items if item.get("key", "").strip()
        ]

        if not valid_items:
            return {}

        schema = {"type": "object", "properties": {}, "required": []}

        for item in valid_items:
            key = item["key"].strip()
            if not key:
                continue

            field_schema: Dict[str, Any] = {"type": item.get("type", "string")}

            # Add description if provided
            if item.get("description", "").strip():
                field_schema["description"] = item["description"].strip()

            # Handle enum values for string types
            if item.get("type") == "string" and item.get("enum_values", "").strip():
                enum_list = [
                    v.strip() for v in item["enum_values"].split(",") if v.strip()
                ]
                if enum_list:
                    field_schema["enum"] = enum_list

            # Handle array type
            if item.get("type") == "array":
                field_schema["items"] = {"type": "string"}  # Default to string items

            schema["properties"][key] = field_schema

            # Add to required fields if marked as required
            if item.get("required", "false").lower() == "true":
                schema["required"].append(key)

        return schema

    def rebuild_schema_ui(self):
        """Rebuild the schema UI."""
        if self.schema_container:
            self.schema_container.clear()
            self._build_schema_ui()

    def render(self) -> ui.column:
        """Render the schema panel UI."""
        self.schema_container = ui.column().classes("w-full")
        self._build_schema_ui()
        return self.schema_container

    def _build_schema_ui(self):
        """Build the schema input UI."""
        if not self.schema_container:
            return

        with self.schema_container:
            # Header with add button
            with ui.row().classes("w-full items-center mb-4"):
                ui.label("JSON Schema Definition").classes("text-lg font-semibold")
                ui.button(
                    "Add Field", icon="add", on_click=self.add_schema_field
                ).classes("ml-auto").props("flat dense")

            # Help text
            ui.label(
                "Define the structure for JSON output. All fields default to required (recommended for OpenAI models)."
            ).classes("text-sm text-gray-600 mb-4")

            # Schema fields
            for i, item in enumerate(self.schema_items):
                self._build_schema_field_ui(i, item)

    def _build_schema_field_ui(self, index: int, item: Dict[str, str]):
        """Build UI for a single schema field."""
        with ui.card().classes("w-full p-4 mb-2"):
            with ui.row().classes("w-full items-start gap-4"):
                # Field name
                ui.input(
                    label="Field Name",
                    value=item.get("key", ""),
                    on_change=lambda e, idx=index: self.update_schema_field(
                        idx, "key", e.value
                    ),
                ).classes("flex-1").props('dense debounce="300"')

                # Data type
                ui.select(
                    options=self.data_types,
                    label="Type",
                    value=item.get("type", "string"),
                    on_change=lambda e, idx=index: self.update_schema_field(
                        idx, "type", e.value
                    ),
                ).classes("w-32").props("dense")

                # Required checkbox
                ui.checkbox(
                    text="Required",
                    value=item.get("required", "true") == "true",
                    on_change=lambda e, idx=index: self.update_schema_field(
                        idx, "required", "true" if e.value else "false"
                    ),
                ).classes("mt-2")

                # Remove button
                ui.button(
                    icon="delete",
                    on_click=lambda e, idx=index: self.remove_schema_field(idx),
                ).classes("mt-2").props("flat dense color=negative")

            # Description (full width)
            ui.input(
                label="Description",
                value=item.get("description", ""),
                on_change=lambda e, idx=index: self.update_schema_field(
                    idx, "description", e.value
                ),
            ).classes("w-full mt-2").props('dense debounce="300"')

            # Enum values for string type
            if item.get("type") == "string":
                ui.input(
                    label="Enum Values (comma-separated, optional)",
                    value=item.get("enum_values", ""),
                    on_change=lambda e, idx=index: self.update_schema_field(
                        idx, "enum_values", e.value
                    ),
                    placeholder="value1, value2, value3",
                ).classes("w-full mt-2").props('dense debounce="300"')

    def _notify_change(self):
        """Notify parent component of schema changes."""
        if self.on_schema_change:
            self.on_schema_change(self.schema_items)
