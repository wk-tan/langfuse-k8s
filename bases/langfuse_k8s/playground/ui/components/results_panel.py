"""
ResultsPanel component for displaying dataset test results.
Shows results in an accordion format with modal details view.
"""

from typing import Any, Dict, List, Optional

from nicegui import ui


class ResultsPanel:
    """Component for displaying dataset test results in a user-friendly format."""

    def __init__(self):
        """Initialize ResultsPanel component."""
        self.results: List[Dict[str, Any]] = []
        self.results_container: Optional[ui.column] = None
        self.modal_dialog: Optional[ui.dialog] = None

    def set_results(self, results: List[Dict[str, Any]]):
        """Set the results to display."""
        print(f"DEBUG: Setting results, got {len(results or [])} items")  # Debug
        if results:
            print(
                f"DEBUG: First result keys: {list(results[0].keys()) if results[0] else 'No keys'}"
            )  # Debug
            print(
                f"DEBUG: Sample result input: {results[0].get('input', 'No input')[:100]}..."
            )  # Debug
        self.results = results or []
        self.rebuild_results_ui()

    def clear_results(self):
        """Clear all results."""
        self.results = []
        self.rebuild_results_ui()

    def _truncate_text(self, text: str, max_length: int = 100) -> str:
        """Truncate text to specified length with ellipsis."""
        if len(text) <= max_length:
            return text
        return text[:max_length] + "..."

    def _get_status_icon(self, result: Dict[str, Any]) -> str:
        """Get status icon based on result."""
        # Check if there was an error in the output
        output = result.get("output", "")
        if "Error" in output or "error" in output or "failed" in output.lower():
            return "❌"
        return "✅"

    def _create_result_accordion(self, index: int, result: Dict[str, Any]):
        """Create an accordion for a single result."""
        input_text = result.get("input", "")
        output_text = result.get("output", "")
        status_icon = self._get_status_icon(result)

        # Create preview text for accordion header
        input_preview = self._truncate_text(input_text, 60)

        with ui.expansion(
            f"{status_icon} Row {index + 1}: {input_preview}", icon="play_arrow"
        ).classes("w-full mb-2") as expansion:
            with ui.row().classes("w-full gap-4"):
                # Left side - Input
                with ui.column().classes("flex-1"):
                    ui.markdown("**Input:**").classes(
                        "mb-2 font-semibold text-blue-600"
                    )
                    with ui.card().classes("w-full p-3 bg-blue-50"):
                        ui.markdown(input_text).classes("text-sm whitespace-pre-wrap")

                # Right side - Output
                with ui.column().classes("flex-1"):
                    ui.markdown("**Output:**").classes(
                        "mb-2 font-semibold text-green-600"
                    )
                    with ui.card().classes("w-full p-3 bg-green-50"):
                        ui.markdown(output_text).classes("text-sm whitespace-pre-wrap")

            # Action buttons
            with ui.row().classes("w-full justify-end mt-3 gap-2"):
                ui.button(
                    "📋 Copy Input",
                    on_click=lambda: self._copy_to_clipboard(input_text),
                ).props("flat").classes(
                    "text-blue-600 hover:bg-blue-50 rounded transition-colors"
                )

                ui.button(
                    "📋 Copy Output",
                    on_click=lambda: self._copy_to_clipboard(output_text),
                ).props("flat").classes(
                    "text-blue-500 hover:bg-blue-50 rounded transition-colors"
                )

                ui.button(
                    "🔍 View Details",
                    on_click=lambda _, idx=index: self._show_modal_details(idx),
                ).props("flat").classes(
                    "text-blue-700 hover:bg-blue-50 rounded transition-colors"
                )

    def _copy_to_clipboard(self, text: str):
        """Copy text to clipboard."""
        ui.run_javascript(f"navigator.clipboard.writeText(`{text}`)")
        ui.notify("Copied!", type="positive")

    def _show_modal_details(self, index: int):
        """Show detailed view in popup dialog."""
        result = self.results[index]

        with ui.dialog() as dialog:
            with ui.card().style("min-width: 80vw; max-width: 90vw; min-height: 80vh"):
                # Header
                with ui.row().classes("w-full justify-between items-center mb-4"):
                    ui.markdown(f"## Result {index + 1} Details").classes("m-0")
                    ui.button("✕", on_click=dialog.close).props("flat round")

                # Content in two columns
                with ui.row().classes("w-full gap-6").style("height: 60vh"):
                    with ui.column().classes("flex-1"):
                        ui.markdown("### Input").classes("mb-3")
                        with ui.scroll_area().style("height: 50vh"):
                            ui.markdown(result.get("input", "")).classes(
                                "whitespace-pre-wrap p-4 bg-blue-50 rounded"
                            )

                    with ui.column().classes("flex-1"):
                        ui.markdown("### Output").classes("mb-3")
                        with ui.scroll_area().style("height: 50vh"):
                            ui.markdown(result.get("output", "")).classes(
                                "whitespace-pre-wrap p-4 bg-green-50 rounded"
                            )

                # Footer
                with ui.row().classes("w-full justify-between mt-4"):
                    with ui.row().classes("gap-2"):
                        ui.button(
                            "📋 Copy Input",
                            on_click=lambda: self._copy_to_clipboard(
                                result.get("input", "")
                            ),
                        ).classes(
                            "bg-blue-500 hover:bg-blue-600 text-white rounded-lg transition-colors"
                        )
                        ui.button(
                            "📋 Copy Output",
                            on_click=lambda: self._copy_to_clipboard(
                                result.get("output", "")
                            ),
                        ).classes(
                            "bg-blue-400 hover:bg-blue-500 text-white rounded-lg transition-colors"
                        )
                    ui.button("Close", on_click=dialog.close).classes(
                        "bg-blue-300 hover:bg-blue-400 text-white rounded-lg transition-colors"
                    )

        dialog.open()

    def rebuild_results_ui(self):
        """Rebuild the results display."""
        print(
            f"DEBUG: Rebuilding UI, container exists: {self.results_container is not None}, results count: {len(self.results)}"
        )  # Debug
        if not self.results_container:
            return

        self.results_container.clear()

        with self.results_container:
            if not self.results:
                print("DEBUG: No results - showing empty message")  # Debug
                ui.markdown(
                    "*No results to display. Run tests to see results here.*"
                ).classes("text-gray-400 italic text-center p-8")
                return

            print(f"DEBUG: Rendering {len(self.results)} results...")  # Debug

            # Results accordions (no header - user will add their own)
            for i, result in enumerate(self.results):
                self._create_result_accordion(i, result)

            # Clear results action
            with ui.row().classes("w-full justify-center mt-6"):
                ui.button(
                    "🗑️ Clear Results", on_click=self._confirm_clear_results
                ).classes(
                    "bg-red-400 hover:bg-red-500 text-white rounded-lg transition-colors"
                )

    def _confirm_clear_results(self):
        """Confirm before clearing results."""
        with ui.dialog() as dialog, ui.card():
            ui.markdown("### Confirm Clear Results")
            ui.markdown("Are you sure you want to clear all test results?")

            with ui.row().classes("w-full justify-end mt-4 gap-2"):
                ui.button("Cancel", on_click=dialog.close).props("flat").classes(
                    "text-blue-600 hover:bg-blue-50 rounded transition-colors"
                )
                ui.button(
                    "Clear Results",
                    on_click=lambda: [self.clear_results(), dialog.close()],
                ).classes(
                    "bg-red-500 hover:bg-red-600 text-white rounded-lg transition-colors"
                )

        dialog.open()

    def build_ui(self):
        """Build the results panel UI."""
        with ui.column().classes("w-full"):
            self.results_container = ui.column().classes("w-full")
            self.rebuild_results_ui()  # Initial build
