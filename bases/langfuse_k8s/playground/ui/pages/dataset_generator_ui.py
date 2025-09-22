"""
UI utilities and helper methods for the Dataset Generator.
"""

from nicegui import ui


class DatasetGeneratorUI:
    """UI utilities and preview components for the dataset generator."""

    def __init__(self, wizard):
        self.wizard = wizard

    def create_step_indicator(self):
        """Create the step indicator at the top of the page."""
        steps = [
            "Select Prompts",
            "Choose Dataset",
            "Validate Data",
            "Map Variables",
            "Generate Dataset",
        ]

        with ui.row().classes(
            "w-full justify-center mb-4"
        ) as self.wizard.step_indicator:
            for i, step_name in enumerate(steps, 1):
                # Step circle
                if i < self.wizard.current_step:
                    # Completed step
                    circle_classes = "w-10 h-10 rounded-full bg-green-500 text-white flex items-center justify-center font-bold"
                    icon = "✓"
                elif i == self.wizard.current_step:
                    # Current step
                    circle_classes = "w-10 h-10 rounded-full bg-blue-500 text-white flex items-center justify-center font-bold"
                    icon = str(i)
                else:
                    # Future step
                    circle_classes = "w-10 h-10 rounded-full bg-gray-300 text-gray-600 flex items-center justify-center font-bold"
                    icon = str(i)

                with ui.column().classes("items-center"):
                    with ui.element("div").classes(circle_classes):
                        ui.label(icon).classes("text-sm")
                    ui.label(step_name).classes("text-xs mt-2 text-center max-w-20")

                # Connector line (except for last step)
                if i < len(steps):
                    line_classes = "w-16 h-1 mt-5" + (
                        " bg-green-500"
                        if i < self.wizard.current_step
                        else " bg-gray-300"
                    )
                    ui.element("div").classes(line_classes)

    def create_navigation_buttons(self):
        """Create navigation buttons for the wizard."""
        with ui.row().classes(
            "w-full justify-between mt-4"
        ) as self.wizard.navigation_buttons:
            # Previous button (hide on first step)
            if self.wizard.current_step > 1:
                prev_button = ui.button(
                    "← Previous", on_click=self.wizard.go_previous_step
                )
                prev_button.classes(
                    "bg-gray-500 hover:bg-gray-600 text-white px-6 py-2 rounded"
                )
            else:
                # Empty spacer to maintain layout on first step
                ui.label("")

            # Step info
            ui.label(
                f"Step {self.wizard.current_step} of {self.wizard.total_steps}"
            ).classes("text-gray-600 mt-2")

            # Next button (hide on last step)
            if self.wizard.current_step < self.wizard.total_steps:
                next_button = ui.button("Next →", on_click=self.wizard.go_next_step)
                next_button.classes(
                    "bg-blue-500 hover:bg-blue-600 text-white px-6 py-2 rounded"
                )

                # Disable next if current step requirements not met
                if not self.wizard.can_proceed_to_next_step():
                    next_button.disable()

    def create_expandable_preview(self):
        """Create expandable preview with delete functionality."""
        if not self.wizard.generated_data:
            ui.markdown("*No preview data available*").classes("text-gray-400 italic")
            return

        # Using accordion-style expansion - one item per accordion
        for i, item_data in enumerate(self.wizard.generated_data):
            item_id = item_data.get("item_id", f"item_{i}")
            variable_count = len(
                [k for k in item_data.keys() if k not in ["item_id", "item_input"]]
            )

            with ui.card().classes("w-full mb-2 border border-gray-200"):
                # Header row with expand/collapse and delete
                with ui.row().classes(
                    "w-full items-center justify-between p-3 cursor-pointer hover:bg-gray-50"
                ):
                    # Left side - item info and expand icon
                    with ui.row().classes("items-center gap-3 flex-1") as header_row:
                        expand_icon = ui.icon("expand_more").classes("text-gray-600")
                        ui.label(f"Dataset Item: {item_id}").classes("font-medium")
                        ui.label(f"({variable_count} variables)").classes(
                            "text-sm text-gray-500"
                        )

                    # Right side - view original data and delete buttons
                    with ui.row().classes("gap-2"):
                        ui.button(
                            icon="visibility",
                            on_click=lambda idx=i: self.show_original_data_modal(idx),
                        ).props('flat color="primary" size="sm"').tooltip(
                            "View original data"
                        )
                        ui.button(
                            icon="delete",
                            on_click=lambda idx=i: self.delete_preview_item(idx),
                        ).props('flat color="negative" size="sm"').tooltip(
                            "Delete item"
                        )

                # Expandable content
                content_container = (
                    ui.column().classes("w-full px-3 pb-3").style("display: none;")
                )
                expanded = False

                # Fix closure issue by capturing variables in the function definition
                def create_toggle_expand(container, icon, data, index):
                    def toggle_expand():
                        nonlocal expanded
                        expanded = not expanded
                        if expanded:
                            container.style("display: block;")
                            icon.props("name=expand_less")
                            # Populate content when expanded with the specific item data
                            self.populate_item_content(container, data, index)
                        else:
                            container.style("display: none;")
                            icon.props("name=expand_more")
                            container.clear()

                    return toggle_expand

                header_row.on(
                    "click",
                    create_toggle_expand(content_container, expand_icon, item_data, i),
                )

    def populate_item_content(self, container, item_data, index):
        """Populate the expanded content for a preview item."""
        container.clear()

        with container:
            # Show generated variables only (original data moved to modal)
            ui.markdown("**Generated Variables:**").classes("mb-3 text-green-600")

            # Display each variable in a clean card format
            for key, value in item_data.items():
                if key not in ["item_id", "item_input"]:
                    with ui.card().classes(
                        "p-4 mb-3 bg-green-50 border-l-4 border-green-400"
                    ):
                        ui.markdown(f"**{key}:**").classes(
                            "text-sm font-semibold mb-2 text-green-700"
                        )
                        # Show full value in a scrollable area if long
                        value_str = str(value)
                        if len(value_str) > 300:
                            with ui.scroll_area().style("height: 150px;"):
                                ui.label(value_str).classes(
                                    "text-sm whitespace-pre-wrap"
                                )
                        else:
                            ui.label(value_str).classes("text-sm whitespace-pre-wrap")

    def delete_preview_item(self, index):
        """Delete a preview item with confirmation."""
        if 0 <= index < len(self.wizard.generated_data):
            item_id = self.wizard.generated_data[index].get("item_id", f"item_{index}")

            with ui.dialog() as delete_dialog:
                with ui.card():
                    ui.markdown(f"## Delete Item {index + 1}?").classes("mb-4")
                    ui.markdown(
                        f"Are you sure you want to delete **{item_id}** from the dataset preview?"
                    ).classes("mb-4")

                    with ui.row().classes("w-full justify-end gap-2"):
                        ui.button("Cancel", on_click=delete_dialog.close).classes(
                            "bg-gray-500 text-white"
                        )

                        def confirm_delete():
                            self.wizard.generated_data.pop(index)
                            ui.notify(f"Deleted item {item_id}", type="positive")
                            delete_dialog.close()
                            self.wizard.rebuild_ui()  # Refresh the preview

                        ui.button("Delete", on_click=confirm_delete).classes(
                            "bg-red-500 text-white"
                        )

            delete_dialog.open()

    def show_original_data_modal(self, index):
        """Show original dataset data in a modal."""
        if 0 <= index < len(self.wizard.generated_data):
            item_data = self.wizard.generated_data[index]
            item_id = item_data.get("item_id", f"item_{index}")
            original_data = item_data.get("item_input", {})

            with ui.dialog() as data_dialog:
                with ui.card().style("min-width: 600px; max-height: 80vh;"):
                    ui.markdown(f"## Original Dataset Item: {item_id}").classes("mb-4")

                    if not original_data:
                        ui.markdown("*No original data available*").classes(
                            "text-gray-400 italic"
                        )
                    else:
                        with ui.scroll_area().style("height: 400px;"):
                            with ui.card().classes("p-4 bg-blue-50"):
                                for key, value in original_data.items():
                                    ui.markdown(f"**{key}:**").classes(
                                        "text-sm font-semibold mb-1 text-blue-700"
                                    )
                                    value_str = str(value)
                                    ui.label(value_str).classes(
                                        "text-sm mb-4 whitespace-pre-wrap"
                                    )

                    with ui.row().classes("w-full justify-end mt-4"):
                        ui.button("Close", on_click=data_dialog.close).classes(
                            "bg-gray-500 text-white"
                        )

            data_dialog.open()
