"""
NiceGUI Prompt Playground - Refactored Component Architecture

A modern, component-based approach to the prompt playground with:
- Cleaner separation of concerns
- Reusable UI components
- Better maintainability
- Simpler state management
"""

from typing import Any, Dict, List, Optional

# Import auth manager
from langfuse_k8s.playground.core.auth.manager import auth_manager
from langfuse_k8s.playground.core.services import prompt_service

# Import services
from langfuse_k8s.playground.core.services.dataset_service import dataset_service
from langfuse_k8s.playground.core.services.global_state import global_state
from langfuse_k8s.playground.core.services.project_service import (
    load_datasets_for_project,
    load_prompts_for_project,
)
from langfuse_k8s.playground.core.services.shared_prompt_utils import (
    convert_json_schema_to_items,
)
from langfuse_k8s.playground.core.utils.common import validate_schema_compatibility

# Import UI components
from langfuse_k8s.playground.ui.components.chat_editor_panel import ChatEditorPanel
from langfuse_k8s.playground.ui.components.dataset_panel import DatasetPanel
from langfuse_k8s.playground.ui.components.message_editor import MessageEditor
from langfuse_k8s.playground.ui.components.model_settings import ModelSettings
from langfuse_k8s.playground.ui.components.schema_panel import SchemaPanel
from langfuse_k8s.playground.ui.components.variables_panel import VariablesPanel
from nicegui import ui


class PromptPlayground:
    """Main orchestrator for the prompt playground interface."""

    def __init__(self):
        # Initialize components (removed project_selector)
        self.model_settings = ModelSettings(
            on_settings_change=self.on_model_settings_change
        )
        self.message_editor = MessageEditor(on_messages_change=self.on_messages_change)
        self.variables_panel = VariablesPanel(
            on_variables_change=self.on_variables_change
        )
        self.schema_panel = SchemaPanel(on_schema_change=self.on_schema_change)
        self.dataset_panel = DatasetPanel(
            on_run_tests=self.on_dataset_run_tests,
            get_current_project=self.get_current_project,
            on_results_change=lambda _results: self._notify_attachments_changed(),
        )
        self.chat_editor_panel = ChatEditorPanel(
            get_target_content=self.message_editor.get_edit_target_content,
            set_target_content=self.message_editor.set_edit_target_content,
            get_model_config=self.model_settings.get_config,
            get_project_name=self.get_current_project,
            get_session_info=auth_manager.get_session_info_for_langfuse,
            get_source_prompt_name=lambda: self.current_prompt,
            get_attachable_outputs=self.get_attachable_outputs,
        )

        # Current state
        self.current_prompt: Optional[str] = None
        self.schema_items: List[Dict[str, str]] = []

        # Prompt selector UI
        self.prompt_select: Optional[ui.select] = None

        # UI elements for input/output display
        self.input_display: Optional[ui.markdown] = None
        self.output_display: Optional[ui.markdown] = None
        self._running_notification: Optional[Any] = None
        self.run_prompt_button: Optional[ui.button] = None

        # Loading state to prevent recursive calls
        self._loading_prompt = False

        # Register with global state for project changes
        global_state.register_project_change_callback(self.on_project_change)

        # Initialize with current project state
        current_project = global_state.get_current_project()
        if current_project:
            self.on_project_change(current_project)

    def on_project_change(self, project_name: Optional[str]):
        """Handle project selection change."""
        try:
            # Clear current prompt data when project changes
            self.message_editor.clear_messages()
            self.variables_panel.clear_variables()
            self.schema_panel.set_schema_items([])
            self.current_prompt = None
            self.chat_editor_panel.reset()

            # Update prompt selector options
            if self.prompt_select and hasattr(self.prompt_select, "options"):
                try:
                    if project_name:
                        prompts = load_prompts_for_project(project_name)
                        self.prompt_select.options = prompts  # pyright: ignore
                    else:
                        self.prompt_select.options = {}  # pyright: ignore
                    self.prompt_select.value = None  # pyright: ignore
                    self.prompt_select.update()  # pyright: ignore
                except Exception as e:
                    print(f"Warning: Could not update prompt selector: {e}")

            # Update dataset options for new project
            try:
                if project_name:
                    dataset_options = load_datasets_for_project(project_name)
                    self.dataset_panel.set_dataset_options(dataset_options)
                else:
                    # Clear dataset options if no project selected
                    self.dataset_panel.set_dataset_options({})
            except Exception as e:
                print(f"Warning: Could not update dataset options: {e}")

        except Exception as e:
            print(f"Error in playground project change callback: {e}")
            # Continue execution - don't crash the callback system

    def on_model_settings_change(self, config: Dict[str, Any]):
        """Handle model settings change."""
        # Model settings are managed by the component, just pass through
        pass

    def on_messages_change(self, messages: List[Dict[str, str]]):
        """Handle messages change."""
        # Update variables when messages change
        self.variables_panel.detect_variables_from_messages(messages)

    def on_variables_change(self, variables: Dict[str, str]):
        """Handle variables change."""
        # Variables are managed by the component, just pass through
        pass

    def on_schema_change(self, schema_items: List[Dict[str, str]]):
        """Handle schema change."""
        # Update stored schema items
        self.schema_items = schema_items

    def get_current_project(self) -> Optional[str]:
        """Get the current project name for dataset panel."""
        return global_state.get_current_project()

    def get_attachable_outputs(self) -> List[Dict[str, str]]:
        """Snapshot live outputs the chat-edit panel can attach as context.

        Pulls from:
        - The Prompt tab's most recent run (input_display + output_display).
        - Every dataset result currently in the results panel.
        """
        items: List[Dict[str, str]] = []

        # Prompt tab output (if the user has run a prompt in this session).
        prompt_input = self.input_display.content if self.input_display else ""
        prompt_output = self.output_display.content if self.output_display else ""
        if (
            prompt_input
            and prompt_output
            and not prompt_output.startswith(("🔄", 'Click "▶'))
        ):
            items.append(
                {
                    "id": "prompt-tab",
                    "label": "Prompt tab — last run",
                    "input": prompt_input,
                    "output": prompt_output,
                }
            )

        # Dataset results.
        dataset_results = self.dataset_panel.results_panel.results
        for i, row in enumerate(dataset_results):
            input_text = str(row.get("input", ""))
            output_text = str(row.get("output", ""))
            if not (input_text or output_text):
                continue
            preview = (input_text or output_text).replace("\n", " ")[:50]
            items.append(
                {
                    "id": f"dataset-{i}",
                    "label": f"Dataset row {i + 1} — {preview}",
                    "input": input_text,
                    "output": output_text,
                }
            )

        return items

    def _notify_attachments_changed(self):
        """Tell the chat panel the attachable-outputs list may have changed."""
        try:
            self.chat_editor_panel.on_outputs_changed()
        except Exception as e:
            print(f"Warning: chat_editor_panel.on_outputs_changed failed: {e}")

    async def on_dataset_run_tests(self, selected_row_indices: List[int]):
        """Handle dataset test execution from dataset panel."""
        try:
            # Clear previous results immediately to avoid confusion
            self.dataset_panel.results_panel.clear_results()

            # Get current selections from local state
            project_name = global_state.get_current_project()
            prompt_name = self.current_prompt

            if not project_name:
                raise ValueError("No project selected")
            if not prompt_name:
                raise ValueError("No prompt selected")

            if not selected_row_indices:
                raise ValueError("No dataset items selected")

            # Get current state from components
            messages = self.message_editor.get_non_empty_messages()
            model_config = self.model_settings.get_config()
            prompt_type = self.message_editor.prompt_type

            # Validate schema compatibility before execution
            model = model_config.get("model")
            provider = model_config.get("provider")
            has_schema = bool(self.schema_items)
            is_valid, error_message = validate_schema_compatibility(
                model, provider, has_schema
            )
            if not is_valid:
                ui.notify(error_message, type="negative", timeout=8000)
                return

            # Validate variables compatibility - Dataset can have MORE variables than prompt (superset)
            prompt_variables = set(self.variables_panel.get_variables().keys())
            dataset_variables = set(self.dataset_panel.get_available_variables())

            # Check if prompt variables are a subset of dataset variables
            missing_in_dataset = prompt_variables - dataset_variables
            if missing_in_dataset:
                raise ValueError(
                    f"Dataset missing required variables: {', '.join(missing_in_dataset)}. "
                    f"Prompt requires: {', '.join(sorted(prompt_variables))}. "
                    f"Dataset has: {', '.join(sorted(dataset_variables))}"
                )

            # Get schema items from schema panel
            schema_items = self.schema_panel.get_schema_items()

            # Get session info for langfuse tracing
            session_info = auth_manager.get_session_info_for_langfuse()

            # Define callback for progressive result display
            def on_single_result(result):
                """Callback to display each result as it completes."""
                print("DEBUG: Received single result, adding to UI")
                self.dataset_panel.add_result(result)

            # Execute tests using dataset service (it manages its own selections internally)
            results, error = await dataset_service.run_dataset_tests(
                project_name=project_name,
                prompt_name=prompt_name,
                prompt_type=prompt_type,
                messages=messages,
                schema_items=schema_items,
                upstream_items=[],
                model_config=model_config,
                user_email=session_info["user_email"],
                session_id=session_info["session_id"],
                on_result_callback=on_single_result,
            )

            if error:
                ui.notify(f"Error running tests: {error}", type="negative")
                print(f"DEBUG: Test error: {error}")  # Debug
                # Re-enable run tests button on error from dataset service
                if self.dataset_panel.run_tests_button:
                    self.dataset_panel.run_tests_button.props("disable=false")
            else:
                results_count = len(results) if results else 0
                print(
                    f"DEBUG: Tests completed, results count: {results_count}"
                )  # Debug
                ui.notify(f"Completed tests on {results_count} items!", type="positive")
                # Results are already displayed progressively via callback
                # Just dismiss the running notification from the dataset panel
                if self.dataset_panel._running_notification:
                    self.dataset_panel._running_notification.dismiss()
                # Re-enable run tests button on successful completion
                if self.dataset_panel.run_tests_button:
                    self.dataset_panel.run_tests_button.props("disable=false")

        except Exception as e:
            # Dismiss running notification on error
            if self.dataset_panel._running_notification:
                self.dataset_panel._running_notification.dismiss()
            # Re-enable run tests button on error
            if self.dataset_panel.run_tests_button:
                self.dataset_panel.run_tests_button.props("disable=false")
            ui.notify(f"Error running tests: {str(e)}", type="negative")

    def load_prompt_content(self, project_name: str, prompt_name: str):
        """Load prompt content and update all relevant components."""
        # Prevent recursive calls during prompt loading
        if self._loading_prompt:
            return

        self._loading_prompt = True

        try:
            # Use the prompt service to load content
            result = prompt_service.load_prompt_content(project_name, prompt_name)

            if "error" in result:
                ui.notify(f"Error loading prompt: {result['error']}", type="negative")
                return

            # Update model settings from prompt config
            if "prompt_config" in result:
                self.model_settings.update_config(result["prompt_config"])

            # Update messages from prompt data
            if result["prompt_type"] == "text":
                # For text prompts, create a system message
                messages = [{"role": "system", "content": result["prompt_data"]}]
            else:
                # For chat prompts, use the message structure directly
                messages = (
                    result["prompt_data"]
                    if result["prompt_data"]
                    else [
                        {"role": "system", "content": ""},
                        {"role": "user", "content": ""},
                    ]
                )

            self.message_editor.set_messages(messages, result["prompt_type"])

            # Load schemas into schema panel
            if "schemas" in result and result["schemas"]:
                schema_items = convert_json_schema_to_items(result["schemas"])
                self.schema_panel.set_schema_items(schema_items)
            else:
                # Clear schema panel if no schemas
                self.schema_panel.set_schema_items([])

            ui.notify(f"Loaded prompt: {prompt_name}", type="positive")

        except Exception as e:
            ui.notify(f"Error loading prompt: {str(e)}", type="negative")
        finally:
            self._loading_prompt = False

    def build_prompt_selector(self):
        """Build the prompt selector UI (project is handled in header)."""
        current_project = global_state.get_current_project()

        # Get prompts for current project
        prompt_options = (
            load_prompts_for_project(current_project) if current_project else {}
        )

        # Title section
        ui.markdown("## 🎯 Select Source Prompt").classes("text-blue-700 mb-4")

        with ui.row().classes("w-full gap-4 mb-4"):
            self.prompt_select = ui.select(
                prompt_options,
                label="Select Prompt",
                value=self.current_prompt,
            ).classes("flex-1")

            def on_prompt_change(e):
                """Handle prompt selection change."""
                self.current_prompt = e.value
                self.chat_editor_panel.reset()
                # Get current project dynamically instead of using stale closure variable
                active_project = global_state.get_current_project()
                if e.value and active_project:
                    self.load_prompt_content(active_project, e.value)

            self.prompt_select.on_value_change(on_prompt_change)

            # Refresh button to reload prompts
            def refresh_prompts():
                # Get current project dynamically
                active_project = global_state.get_current_project()
                if active_project:
                    updated_prompts = load_prompts_for_project(active_project)
                    self.prompt_select.options = updated_prompts  # pyright: ignore
                    self.prompt_select.update()  # pyright: ignore
                    ui.notify("Prompts refreshed!", type="positive")
                else:
                    ui.notify("No project selected", type="warning")

            ui.button("🔄", on_click=refresh_prompts).classes(
                "w-10 bg-blue-100 hover:bg-blue-200 text-blue-600 rounded transition-colors"
            )

    def run_prompt(self):
        """Execute the prompt with current configuration."""
        # Get current model configuration for validation
        model_config = self.model_settings.get_config()
        model = model_config.get("model")
        provider = model_config.get("provider")
        has_schema = bool(self.schema_items)

        # Validate schema compatibility before execution
        is_valid, error_message = validate_schema_compatibility(
            model, provider, has_schema
        )
        if not is_valid:
            ui.notify(error_message, type="negative", timeout=8000)
            return

        # Disable run button to prevent spam clicks
        if self.run_prompt_button:
            self.run_prompt_button.props("disable")

        # Clear existing output to avoid confusion
        if self.output_display:
            self.output_display.content = "🔄 Running prompt..."
        if self.input_display:
            self.input_display.content = "🔄 Processing..."

        # Show notification immediately and store reference to dismiss it later
        self._running_notification = ui.notification(
            "Running prompt...", type="ongoing", timeout=None
        )

        # ui.timer awaits async callbacks AND sets up the NiceGUI slot
        # stack so ui.notify inside the handler works. The await inside
        # uses prompt_service.run_prompt's own async I/O, so the event
        # loop stays responsive.
        ui.timer(0.0, self._execute_prompt_async, once=True)

    async def _execute_prompt_async(self):
        """Async wrapper to execute prompt without blocking the UI."""
        try:
            # Get current selections from local state (synchronous parts)
            project_name = global_state.get_current_project()
            prompt_name = self.current_prompt

            if not project_name:
                raise ValueError("No project selected")
            if not prompt_name:
                raise ValueError("No prompt selected")

            # Get current state from components (synchronous parts)
            messages = self.message_editor.get_non_empty_messages()
            prompt_type = self.message_editor.prompt_type
            variables = self.variables_panel.get_variables()
            model_config = self.model_settings.get_config()

            # Validate variables
            missing_vars = self.variables_panel.validate_variables()
            if missing_vars:
                raise ValueError(
                    f"Missing values for variables: {', '.join(missing_vars)}"
                )

            # Prepare formatted prompt for input display
            formatted_prompt = self.message_editor.get_formatted_prompt(variables)

            # Update input display immediately
            if self.input_display:
                self.input_display.content = formatted_prompt

            # Get session info for langfuse tracing
            session_info = auth_manager.get_session_info_for_langfuse()

            # Execute the prompt asynchronously
            result, error = await prompt_service.run_prompt(
                project_name=project_name,
                prompt_name=prompt_name,
                prompt_type=prompt_type,
                messages=messages,
                variables=variables,
                schema_items=self.schema_items,
                upstream_items=[],
                model_config=model_config,
                user_email=session_info["user_email"],
                session_id=session_info["session_id"],
            )

            # Dismiss the running notification
            if self._running_notification:
                self._running_notification.dismiss()

            # Re-enable run button
            if self.run_prompt_button:
                self.run_prompt_button.props("disable=false")

            # Update output display
            if error:
                ui.notify(f"Error: {error}", type="negative")
                if self.output_display:
                    self.output_display.content = f"**Error**: {error}"
            else:
                if self.output_display:
                    self.output_display.content = result
                ui.notify("Prompt executed successfully!", type="positive")

            self._notify_attachments_changed()

        except Exception as e:
            # Dismiss the running notification even on error
            if self._running_notification:
                self._running_notification.dismiss()

            # Re-enable run button even on error
            if self.run_prompt_button:
                self.run_prompt_button.props("disable=false")

            ui.notify(f"Error executing prompt: {str(e)}", type="negative")
            if self.output_display:
                self.output_display.content = f"**Failed to execute**: {str(e)}"

    def build_ui(self):
        """Build the complete UI by composing components."""
        # Page styling
        ui.query("body").style(
            "margin: 0; padding: 16px; font-family: system-ui; background: linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%);"
        )

        splitter = (
            ui.splitter(value=75)
            .classes("w-full")
            .style("height: calc(100vh - 120px); width: 100%")
        )
        with splitter.before:
            main_column = (
                ui.column()
                .classes("w-full mx-auto gap-4 pr-4")
                .style("max-width: 100%; width: 100%")
            )
        with splitter.after:
            with ui.column().classes("w-full h-full pl-4"):
                self.chat_editor_panel.build_ui()

        with main_column:
            # Prompt selection only (project is in header)
            self.build_prompt_selector()

            # Main tabs (Prompt and Dataset) - match settings panel style
            with ui.tabs().classes(
                "w-full bg-slate-50 rounded-lg border border-slate-200"
            ) as tabs:
                prompt_tab = ui.tab("Prompt").classes("text-slate-600 font-medium")
                dataset_tab = ui.tab("Load Test Set").classes(
                    "text-slate-600 font-medium"
                )

            # Add custom CSS for better tab styling
            ui.add_head_html("""
            <style>
            /* Main tabs styling - dark grey-black theme */
            .q-tab--active {
                background-color: #374151 !important;
                color: white !important;
                border-radius: 6px !important;
                margin: 2px !important;
                box-shadow: 0 2px 4px rgba(55, 65, 81, 0.3) !important;
            }
            .q-tab {
                transition: all 0.2s ease !important;
                margin: 2px !important;
                border-radius: 4px !important;
            }
            .q-tab:hover:not(.q-tab--active) {
                background-color: #f3f4f6 !important;
                color: #374151 !important;
            }
            /* Settings tabs - darker theme */
            .q-card .q-tabs .q-tab--active {
                background-color: #4b5563 !important;
                color: white !important;
                border-radius: 4px !important;
                margin: 1px !important;
                font-size: 0.875rem !important;
                box-shadow: 0 1px 2px rgba(75, 85, 99, 0.3) !important;
            }
            .q-card .q-tabs .q-tab:hover:not(.q-tab--active) {
                background-color: #e5e7eb !important;
                color: #4b5563 !important;
            }
            /* Left-align all tabs */
            .q-tabs__content {
                justify-content: flex-start !important;
            }
            </style>
            """)

            with (
                ui.tab_panels(tabs, value=prompt_tab)
                .classes("w-full")
                .style("width: 100%")
            ):
                # === PROMPT TAB ===
                with ui.tab_panel(prompt_tab):
                    with ui.column().classes("w-full gap-6").style("width: 100%"):
                        # Section 1: Messages Card
                        with (
                            ui.card()
                            .classes("w-full")
                            .style(
                                "border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"
                            )
                        ):
                            ui.markdown("### 💬 Messages").classes("mb-4 text-blue-700")
                            # Build message editor content directly without its own card wrapper
                            self.message_editor.build_ui_content_only()

                        # Section 2: Settings Card
                        with (
                            ui.card()
                            .classes("w-full")
                            .style(
                                "border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"
                            )
                        ):
                            ui.markdown("### ⚙️ Settings").classes("mb-4 text-blue-700")
                            with ui.tabs().classes(
                                "w-full bg-slate-50 rounded-lg border border-slate-200"
                            ) as settings_tabs:
                                model_tab = ui.tab("MODEL").classes(
                                    "text-slate-600 font-medium text-sm"
                                )
                                variables_tab = ui.tab("VARIABLES").classes(
                                    "text-slate-600 font-medium text-sm"
                                )
                                schema_tab = ui.tab("SCHEMA").classes(
                                    "text-slate-600 font-medium text-sm"
                                )
                                dependencies_tab = ui.tab("DEPENDENCIES").classes(
                                    "text-slate-600 font-medium text-sm"
                                )

                            with ui.tab_panels(settings_tabs, value=model_tab).classes(
                                "w-full"
                            ):
                                # Model settings tab
                                with ui.tab_panel(model_tab):
                                    self.model_settings.build_ui()

                                # Variables tab
                                with ui.tab_panel(variables_tab):
                                    self.variables_panel.build_ui()

                                # Schema tab
                                with ui.tab_panel(schema_tab):
                                    self.schema_panel.render()

                                # Dependencies tab (placeholder for now)
                                with ui.tab_panel(dependencies_tab):
                                    ui.markdown(
                                        "*Upstream prompts functionality coming soon...*"
                                    ).classes("text-gray-400 italic")

                        # Section 3: Run Button Card
                        with (
                            ui.card()
                            .classes("w-full")
                            .style(
                                "border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"
                            )
                        ):
                            self.run_prompt_button = ui.button(
                                "▶ Run Prompt", on_click=self.run_prompt
                            ).classes(
                                "w-full bg-black hover:bg-gray-800 text-white py-3 text-lg font-semibold rounded-lg shadow-md transition-colors"
                            )

                        # Section 4: Output Card
                        with (
                            ui.card()
                            .classes("w-full")
                            .style(
                                "border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"
                            )
                        ):
                            ui.markdown("### 📤 Output").classes("mb-4 text-blue-700")
                            self.output_display = ui.markdown(
                                'Click "▶ Run Prompt" to see output...'
                            ).classes(
                                "min-h-32 p-4 bg-blue-50 rounded border border-blue-200 w-full"
                            )

                            # Input section (accordion, collapsed by default) - inside output card
                            with (
                                ui.expansion(
                                    "Show formatted input prompt", icon="input"
                                )
                                .props("default-closed")
                                .classes("w-full mt-4")
                                .style("width: 100%; border-radius: 8px;")
                            ):
                                self.input_display = ui.markdown(
                                    'Click "Run" to see formatted input...'
                                ).classes(
                                    "p-4 bg-blue-50 rounded border border-blue-200 w-full"
                                )

                # === DATASET TAB ===
                with ui.tab_panel(dataset_tab):
                    # Use the new DatasetPanel component
                    self.dataset_panel.build_ui()

                    # Load initial dataset options after UI is built
                    current_project = global_state.get_current_project()
                    if current_project:
                        dataset_options = load_datasets_for_project(current_project)
                        self.dataset_panel.set_dataset_options(dataset_options)


def create_playground_ui():
    """Create the main playground UI using the new component architecture."""
    playground = PromptPlayground()
    playground.build_ui()
    return playground


# Main entry point for the application
if __name__ in {"__main__", "__mp_main__"}:
    playground = create_playground_ui()
    ui.run(title="Prompt Playground v3", port=8081, show=False)
