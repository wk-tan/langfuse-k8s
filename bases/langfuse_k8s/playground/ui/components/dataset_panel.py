"""
DatasetPanel component for prompt playground dataset testing.
Handles dataset loading, row selection, and test execution.
"""

from typing import Any, Callable, Dict, List, Optional, Set

from langfuse_k8s.playground.core.services.dataset_service import dataset_service
from langfuse_k8s.playground.ui.components.results_panel import ResultsPanel
from nicegui import ui


class DatasetPanel:
    """Component for managing dataset testing interface."""

    def __init__(
        self,
        on_run_tests: Optional[Callable[[List[int]], Any]] = None,
        get_current_project: Optional[Callable[[], Optional[str]]] = None,
        on_results_change: Optional[Callable[[List[Dict[str, Any]]], None]] = None,
    ):
        """
        Initialize DatasetPanel component.

        Args:
            on_run_tests: Callback when tests should be run, receives list of selected row indices
            get_current_project: Function to get current project name
            on_results_change: Optional callback forwarded to the inner
                ResultsPanel — fires whenever dataset results change.
        """
        # Dataset state
        self.current_dataset_items: List[Dict[str, Any]] = []
        self.selected_dataset_rows: Set[int] = set()
        self.custom_column_order: Dict[str, int] = {}  # column_name -> priority rank
        self.available_headers: List[str] = []  # All available column headers

        # Callbacks
        self.on_run_tests = on_run_tests
        self.get_current_project = get_current_project

        # UI elements
        self.dataset_select: Optional[ui.select] = None
        self.dataset_table_container: Optional[ui.column] = None
        self.available_variables_button: Optional[ui.button] = None
        self.available_variables: List[str] = []
        self.selected_count_label: Optional[ui.label] = None
        self._running_notification: Optional[Any] = None
        self.run_tests_button: Optional[ui.button] = None

        # Results panel
        self.results_panel = ResultsPanel(on_results_change=on_results_change)

    def set_dataset_options(self, dataset_options: Dict[str, str]):
        """Update dataset options when project changes."""
        if self.dataset_select:
            self.dataset_select.options = dataset_options
            self.dataset_select.value = None
            self.dataset_select.update()

        # Clear current data when options change
        self.current_dataset_items.clear()
        self.selected_dataset_rows.clear()
        self.rebuild_dataset_table()

        # Clear results when project changes
        self.results_panel.clear_results()

    def load_dataset(self, project_name: str, dataset_name: str):
        """Load dataset items and update UI."""
        try:
            result = dataset_service.load_dataset(project_name, dataset_name)

            if "error" in result:
                ui.notify(f"Error loading dataset: {result['error']}", type="negative")
                return

            # Store dataset items
            self.current_dataset_items = result.get("items", [])
            self.selected_dataset_rows.clear()

            # Also clear the global dataset service selections to sync
            dataset_service.selected_items.clear()

            # Clear previous results when loading new dataset
            self.results_panel.clear_results()

            # Store available variables
            self.available_variables = result.get("variables", [])

            # Update variables button
            if self.available_variables_button:
                var_count = len(self.available_variables)
                if var_count > 0:
                    self.available_variables_button.text = (
                        f"📋 Available Variables ({var_count})"
                    )
                    self.available_variables_button.style("display: block")
                else:
                    self.available_variables_button.style("display: none")

            # Rebuild dataset table
            self.rebuild_dataset_table()

            ui.notify(
                f"Loaded dataset: {dataset_name} ({result['count']} items)",
                type="positive",
            )

        except Exception as e:
            ui.notify(f"Error loading dataset: {str(e)}", type="negative")

    def rebuild_dataset_table(self):
        """Rebuild the dataset table with current items."""
        if not self.dataset_table_container:
            return

        self.dataset_table_container.clear()

        if not self.current_dataset_items:
            with self.dataset_table_container:
                ui.label("No dataset loaded.").classes("text-gray-500 italic")
            return

        # Get all headers from all items to ensure completeness
        all_headers_set = {
            key for item in self.current_dataset_items for key in item["data"].keys()
        }

        # Store available headers for column reordering UI
        self.available_headers = sorted(list(all_headers_set))

        # Apply custom column ordering if user has configured it
        if self.custom_column_order:
            # Sort headers by custom priority (lower numbers first), then alphabetically
            custom_ordered = sorted(
                [col for col in all_headers_set if col in self.custom_column_order],
                key=lambda x: self.custom_column_order[x],
            )
            remaining_headers = sorted(
                [col for col in all_headers_set if col not in self.custom_column_order]
            )
            all_headers = custom_ordered + remaining_headers
        else:
            # Default priority columns that should appear first
            priority_columns = [
                "name",
                "id",
                "title",
                "label",
                "type",
                "category",
                "status",
                "email",
                "country",
            ]
            priority_headers = [
                col for col in priority_columns if col in all_headers_set
            ]
            other_headers = sorted(
                [col for col in all_headers_set if col not in priority_columns]
            )
            all_headers = priority_headers + other_headers

        with self.dataset_table_container:
            # Action buttons
            with ui.row().classes("gap-2 mb-2"):
                ui.button("SELECT ALL", on_click=self.select_all_rows).props(
                    "flat"
                ).classes(
                    "bg-blue-500 hover:bg-blue-600 text-white rounded-lg transition-colors"
                )
                ui.button("CLEAR ALL", on_click=self.clear_all_rows).props(
                    "flat"
                ).classes(
                    "bg-blue-300 hover:bg-blue-400 text-white rounded-lg transition-colors"
                )
                ui.label(f"{len(self.selected_dataset_rows)} rows selected").classes(
                    "text-sm text-gray-600"
                )

                # Column reordering button
                if len(self.available_headers) > 5:  # Only show if many columns
                    ui.button(
                        "📋 Reorder Columns", on_click=self._show_column_reorder_dialog
                    ).props("flat").classes(
                        "bg-gray-500 hover:bg-gray-600 text-white rounded-lg transition-colors ml-auto"
                    )

            # Scrollable table area
            with (
                ui.scroll_area()
                .classes("w-full")
                .style("height: 500px; overflow-x: auto; overflow-y: auto;")
            ):
                with ui.element("div").style(
                    f"min-width: {60 + len(all_headers) * 160}px; width: max-content;"
                ):
                    # === Header row ===
                    headers = ["Select", "#", "Actions", *all_headers]
                    widths = ["w-16", "w-12", "w-20", *["w-40"] * len(all_headers)]
                    with (
                        ui.row()
                        .classes(
                            "bg-gray-100 p-2 font-semibold border-b sticky top-0 z-10"
                        )
                        .style(
                            f"min-width: {60 + len(all_headers) * 160}px; width: max-content; flex-wrap: nowrap;"
                        )
                    ):
                        for text, width in zip(headers, widths):
                            ui.label(text).classes(f"{width} flex-shrink-0 truncate")

                    # === Data rows ===
                    for i, item in enumerate(self.current_dataset_items):
                        # Make entire row clickable for selection
                        def toggle_row_selection(row_idx=i):
                            if row_idx in self.selected_dataset_rows:
                                self.selected_dataset_rows.discard(row_idx)
                                dataset_service.toggle_item_selection(row_idx, False)
                            else:
                                self.selected_dataset_rows.add(row_idx)
                                dataset_service.toggle_item_selection(row_idx, True)
                            # Simple rebuild - accept the scroll jump for now
                            self.rebuild_dataset_table()

                        # Row background color based on selection
                        row_bg = (
                            "bg-blue-100 hover:bg-blue-200"
                            if i in self.selected_dataset_rows
                            else "hover:bg-blue-50"
                        )

                        with (
                            ui.row()
                            .classes(f"p-2 border-b {row_bg}")
                            .style(
                                f"min-width: {60 + len(all_headers) * 160}px; width: max-content; flex-wrap: nowrap;"
                            )
                        ):
                            # Select checkbox
                            ui.checkbox(
                                value=i in self.selected_dataset_rows,
                                on_change=lambda e, row_idx=i: self.on_row_select(
                                    e, row_idx
                                ),
                            ).classes("w-16 flex-shrink-0 cursor-pointer")

                            # Row index
                            ui.label(str(i + 1)).classes(
                                "w-12 text-sm text-gray-600 flex-shrink-0"
                            )

                            # Actions
                            ui.button(
                                "👁️",
                                on_click=lambda _, row_idx=i: self._show_row_details(
                                    row_idx
                                ),
                            ).props("dense flat").classes(
                                "w-20 flex-shrink-0 bg-blue-100 hover:bg-blue-200 text-blue-600 rounded transition-colors"
                            )

                            # Data columns
                            for h in all_headers:
                                value = str(item["data"].get(h, ""))
                                if len(value) > 50:
                                    value = value[:50] + "..."
                                ui.label(value).classes(
                                    "w-40 flex-shrink-0 truncate text-sm"
                                )

                    # Show row count info
                    ui.markdown(
                        f"*Showing all {len(self.current_dataset_items)} rows with {len(all_headers)} columns*"
                    ).classes("text-xs text-gray-500 p-2")

    def _show_row_details(self, row_index: int):
        """Show full row data in modal dialog."""
        if row_index >= len(self.current_dataset_items):
            return

        item = self.current_dataset_items[row_index]
        item_data = item.get("data", {})

        with ui.dialog() as dialog:
            with ui.card().style("min-width: 80vw; max-width: 90vw; min-height: 80vh"):
                # Header
                with ui.row().classes("w-full justify-between items-center mb-4"):
                    ui.markdown(f"## Row {row_index + 1} Details").classes("m-0")
                    ui.button("✕", on_click=dialog.close).props("flat round")

                # Content in scrollable area
                with ui.scroll_area().style("height: 60vh"):
                    with ui.column().classes("w-full gap-3"):
                        for key, value in item_data.items():
                            with ui.card().classes("w-full p-4"):
                                ui.markdown(f"**{key}:**").classes("mb-2 text-blue-600")
                                ui.markdown(str(value)).classes(
                                    "whitespace-pre-wrap text-sm bg-gray-50 p-3 rounded"
                                )

                # Footer
                with ui.row().classes("w-full justify-between mt-4"):
                    ui.button(
                        "📋 Copy All Data",
                        on_click=lambda: self._copy_row_data(item_data),
                    ).classes("bg-blue-500 text-white")
                    ui.button("Close", on_click=dialog.close).classes(
                        "bg-gray-500 text-white"
                    )

        dialog.open()

    def _show_available_variables_modal(self):
        """Show available variables in a modal with copy functionality."""
        if not self.available_variables:
            ui.notify("No variables available in the current dataset", type="warning")
            return

        with ui.dialog() as dialog:
            with ui.card().style("min-width: 500px; max-width: 700px;"):
                # Header
                with ui.row().classes("w-full justify-between items-center mb-4"):
                    ui.markdown(
                        f"## 📋 Available Variables ({len(self.available_variables)})"
                    ).classes("m-0")
                    ui.button("✕", on_click=dialog.close).props("flat round")

                ui.markdown(
                    "Click on any variable to copy it to your clipboard:"
                ).classes("mb-4 text-gray-600")

                # Variables grid
                with ui.scroll_area().style("max-height: 400px;"):
                    with ui.column().classes("w-full gap-2"):
                        for var in self.available_variables:

                            def copy_variable(variable_name=var):
                                ui.run_javascript(
                                    f"navigator.clipboard.writeText('{{{{{variable_name}}}}}');"
                                )
                                ui.notify(
                                    f"Copied {{{{{variable_name}}}}} to clipboard!",
                                    type="positive",
                                )

                            ui.button(
                                f"{{{{{var}}}}}",
                                on_click=lambda _, v=var: copy_variable(v),
                            ).classes(
                                "w-full text-left bg-blue-50 hover:bg-blue-100 text-blue-700 font-mono text-sm py-2 px-4 rounded border border-blue-200 transition-colors"
                            ).style("justify-content: flex-start")

                # Footer
                with ui.row().classes("w-full justify-end mt-4"):
                    ui.button("Close", on_click=dialog.close).classes(
                        "bg-gray-500 text-white"
                    )

        dialog.open()

    def _copy_row_data(self, item_data: Dict[str, Any]):
        """Copy row data to clipboard as JSON."""
        import json

        data_json = json.dumps(item_data, indent=2)
        ui.run_javascript(f"navigator.clipboard.writeText(`{data_json}`)")
        ui.notify("Row data copied to clipboard!", type="positive")

    def select_all_rows(self):
        """Select all visible dataset rows."""
        self.selected_dataset_rows = set(range(len(self.current_dataset_items)))
        # Update global dataset service
        dataset_service.select_all_items(True)
        self.rebuild_dataset_table()

    def clear_all_rows(self):
        """Clear all selected dataset rows."""
        self.selected_dataset_rows.clear()
        # Update global dataset service
        dataset_service.select_all_items(False)
        self.rebuild_dataset_table()

    def on_row_select(self, e, row_idx: int):
        """Handle row selection change."""
        if e.value:
            self.selected_dataset_rows.add(row_idx)
            dataset_service.toggle_item_selection(row_idx, True)
        else:
            self.selected_dataset_rows.discard(row_idx)
            dataset_service.toggle_item_selection(row_idx, False)
        self.rebuild_dataset_table()  # Rebuild to update the count

    def update_selection_count_only(self):
        """Update just the selection count without rebuilding the entire table."""
        # For now, we'll use a lightweight approach - just show a notification
        # A full implementation would require tracking the count label element separately
        count = len(self.selected_dataset_rows)
        # Use a temporary notification instead of full rebuild
        if count > 0:
            ui.notify(f"{count} rows selected", type="info", timeout=1000)

    def _show_column_reorder_dialog(self):
        """Show dialog for reordering columns with ranking dropdowns."""
        with ui.dialog().props("persistent") as dialog:
            with ui.card().style("min-width: 600px; max-height: 80vh;"):
                # Header
                with ui.row().classes("w-full justify-between items-center mb-4"):
                    ui.markdown("## 📋 Reorder Columns").classes("m-0")
                    ui.button("✕", on_click=dialog.close).props("flat round")

                ui.markdown(
                    "Set priority ranking (1-5) for columns you want to see first. Lower numbers appear first."
                ).classes("mb-4 text-gray-600")

                # Scrollable area for column rankings
                with ui.scroll_area().style("height: 400px;"):
                    with ui.column().classes("w-full gap-2"):
                        # Create ranking dropdowns for each column
                        column_selects = {}
                        for col in self.available_headers:
                            with ui.row().classes("w-full items-center gap-2"):
                                ui.label(col).classes("flex-1 text-sm font-medium")

                                # Priority dropdown (None, 1, 2, 3, 4, 5)
                                current_priority = self.custom_column_order.get(
                                    col, None
                                )
                                priority_options = {
                                    None: "Default",
                                    1: "1st",
                                    2: "2nd",
                                    3: "3rd",
                                    4: "4th",
                                    5: "5th",
                                }

                                column_selects[col] = ui.select(
                                    priority_options,
                                    value=current_priority,
                                    label="Priority",
                                ).classes("w-24")

                # Footer buttons
                with ui.row().classes("w-full justify-end mt-4 gap-2"):
                    ui.button(
                        "Reset to Default",
                        on_click=lambda: self._reset_column_order(dialog),
                    ).props("flat").classes("text-gray-600")
                    ui.button("Cancel", on_click=dialog.close).props("flat")
                    ui.button(
                        "Apply Reordering",
                        on_click=lambda: self._apply_column_reorder(
                            column_selects, dialog
                        ),
                    ).classes(
                        "bg-black hover:bg-gray-800 text-white rounded-lg transition-colors"
                    )

        dialog.open()

    def _apply_column_reorder(self, column_selects, dialog):
        """Apply the new column ordering from user selections."""
        # Update custom column order based on user selections
        self.custom_column_order = {}
        for col, select_widget in column_selects.items():
            if select_widget.value is not None:
                self.custom_column_order[col] = select_widget.value

        # Rebuild table with new ordering
        self.rebuild_dataset_table()
        dialog.close()
        ui.notify(
            f"Column ordering applied! {len(self.custom_column_order)} columns prioritized.",
            type="positive",
        )

    def _reset_column_order(self, dialog):
        """Reset to default column ordering."""
        self.custom_column_order = {}
        self.rebuild_dataset_table()
        dialog.close()
        ui.notify("Column ordering reset to default.", type="positive")

    def get_selected_items(self) -> List[Dict[str, Any]]:
        """Get the currently selected dataset items."""
        selected_items = []
        for row_idx in self.selected_dataset_rows:
            if row_idx < len(self.current_dataset_items):
                selected_items.append(self.current_dataset_items[row_idx])
        return selected_items

    def get_selected_row_indices(self) -> List[int]:
        """Get the indices of selected rows."""
        return list(self.selected_dataset_rows)

    def get_available_variables(self) -> List[str]:
        """Get the list of available variables from the current dataset."""
        return self.available_variables.copy()

    def display_results(self, results: List[Dict[str, Any]]):
        """Display test results in the results panel."""
        print(
            f"DEBUG: display_results called with {len(results) if results else 0} results"
        )  # Debug
        # Dismiss running notification
        if self._running_notification:
            print("DEBUG: Dismissing running notification...")  # Debug
            self._running_notification.dismiss()
        else:
            print("DEBUG: No running notification to dismiss")  # Debug

        # Re-enable run tests button
        if self.run_tests_button:
            self.run_tests_button.props("disable=false")

        print("DEBUG: Calling results_panel.set_results...")  # Debug
        self.results_panel.set_results(results)

    def add_result(self, result: Dict[str, Any]):
        """Add a single result to the results panel (without dismissing running notification)."""
        print("DEBUG: add_result called for single result")
        # Add result without dismissing the running notification - tests are still ongoing
        self.results_panel.add_result(result)

    def run_tests(self):
        """Execute the prompt with current configuration."""
        # Show notification immediately and store reference to dismiss it later
        """Trigger test execution if callback is provided."""
        if not self.selected_dataset_rows:
            ui.notify("No dataset items selected", type="warning")
            return

        # Disable run tests button to prevent spam clicks
        if self.run_tests_button:
            self.run_tests_button.props("disable")

        # Show running notification
        print("DEBUG: Creating running notification for dataset tests")
        self._running_notification = ui.notification(
            "Running dataset tests...", type="ongoing", timeout=None
        )
        print(f"DEBUG: Running notification created: {self._running_notification}")
        # Use ui.timer (not asyncio.create_task) so the awaited handler
        # inherits NiceGUI's slot stack — ui.notify inside needs it.
        ui.timer(0.0, self._run_tests_async, once=True)

    async def _run_tests_async(self):
        if self.on_run_tests:
            await self.on_run_tests(list(self.selected_dataset_rows))
        else:
            ui.notify("No test callback configured", type="warning")
            if self._running_notification:
                self._running_notification.dismiss()
            # Re-enable button if no callback configured
            if self.run_tests_button:
                self.run_tests_button.props("disable=false")

    def build_ui(self):
        """Build the dataset panel UI."""
        with ui.column().classes("w-full gap-4"):
            # Dataset selection dropdown
            self.dataset_select = ui.select({}, label="Choose Dataset").classes(
                "w-full"
            )

            def on_dataset_change(e):
                if self.get_current_project and e.value:
                    project_name = self.get_current_project()
                    if project_name:
                        self.load_dataset(project_name, e.value)

            self.dataset_select.on_value_change(on_dataset_change)

            ui.markdown("#### Select rows to test:").classes("mb-2")

            # Dataset table - remove card wrapper for full width
            self.dataset_table_container = ui.column().classes("w-full")

            # Initial state
            with self.dataset_table_container:
                ui.markdown(
                    "*Select a dataset to see available rows for testing*"
                ).classes("text-gray-400 italic p-4")

            # Available Variables button (below table)
            self.available_variables_button = (
                ui.button(
                    "📋 Available Variables",
                    on_click=self._show_available_variables_modal,
                )
                .classes(
                    "w-full bg-blue-500 hover:bg-blue-600 text-white py-2 rounded-lg transition-colors mt-2"
                )
                .style("display: none")
            )  # Hidden by default

            # Run tests button
            self.run_tests_button = ui.button(
                "▶ Run Tests", on_click=self.run_tests
            ).classes(
                "w-full bg-black hover:bg-gray-800 text-white py-3 text-lg font-semibold rounded-lg shadow-md transition-colors mt-4"
            )

            # Results section
            ui.separator().classes("my-6")
            ui.markdown("### 📊 Test Results").classes("mb-4 text-blue-700")
            self.results_panel.build_ui()
