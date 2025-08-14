import gradio as gr
from langfuse_k8s.gcp.vertexai.core import MODEL_PRICING
from langfuse_k8s.playground.ui.schema import (
    ChatPrompt,
    DatasetRow,
    DatasetRowCell,
    SchemaRow,
    TextPrompt,
    UpstreamPromptRow,
    VariantRow,
)
from langfuse_k8s.settings.core import PromptPlaygroundSettings

settings = PromptPlaygroundSettings()  # pyright: ignore

MODEL_CHOICES = [(i.replace("-", " ").title(), i) for i in MODEL_PRICING.keys()]


def create_playground_ui():
    # --- Error Dialog ---
    with gr.Column(visible=False) as error_dialog:
        error_message = gr.HTML("")  # For general/generation errors

    # --- Header ---
    with gr.Row(elem_classes=["header-row"]):
        with gr.Column(scale=7):
            gr.Markdown(f"## 🎯 Prompt Playground (v{settings.VERSION})")

        with gr.Column(scale=3):
            with gr.Row():
                project_dropdown = gr.Dropdown(
                    choices=list(settings.get_langfuse_config().keys()),
                    value=None,
                    label=None,
                    interactive=True,
                    container=False,
                    scale=8,
                )

    gr.Markdown("Test and iterate on your prompts with ease.")

    # --- Main Layout ---
    with gr.Row(elem_classes=["mb-4"]):
        prompt_dropdown = gr.Dropdown(
            choices=[],
            value=None,
            label="Select Prompt",
            interactive=True,
            container=False,
            scale=4,
        )
    with gr.Tabs():
        # --- Prompt Tab ---
        with gr.Tab("Prompt"):
            with gr.Row(equal_height=False):
                # --- Left Panel ---
                with gr.Column(scale=3, elem_classes=["bg-white", "p-2", "rounded-md"]):
                    message_group = gr.Column(elem_id="message_group")
                    with message_group:
                        gr.Markdown("### Prompts")
                        with gr.Row(
                            elem_classes=["mb-2", "items-start", "gap-2"], visible=False
                        ) as row:
                            prompt_text = gr.TextArea(
                                label="Prompt Text",
                                placeholder="Type something...",
                                interactive=True,
                                container=False,
                                elem_id="prompt_text",
                                lines=20,
                                elem_classes=[
                                    "w-full",
                                    "min-h-[500px]",
                                ],
                            )
                            prompt_component = TextPrompt(row, prompt_text)

                        message_components = [
                            _create_message_row(i, i < settings.INITIAL_MESSAGE_ROWS)
                            for i in range(settings.MAX_MESSAGE_ROWS)
                        ]
                        message_components_vis = gr.State(
                            [msg.row.visible for msg in message_components]
                        )

                        with gr.Row(elem_classes=["mb-4"]):
                            add_message_btn = gr.Button(
                                "+ Add Message", variant="secondary", size="sm", scale=0
                            )

                            run_btn = gr.Button(
                                "Run",
                                variant="primary",
                                size="sm",
                                scale=4,
                                elem_id="run_button",
                            )

                    gr.Markdown("### Generation Output")
                    run_prompt_output = gr.DataFrame(
                        headers=["Input", "Output"],
                        datatype=["markdown", "markdown"],
                        row_count=(1, "fixed"),
                        col_count=(2, "fixed"),
                        interactive=False,
                        wrap=True,
                        value=[["", ""]],
                        elem_classes=["output-dataframe"],
                    )

                with gr.Column(scale=1):
                    (
                        provider_dropdown,
                        model_dropdown,
                        temperature_slider,
                        max_tokens_slider,
                        schema_components,
                        add_schema_btn,
                        variant_components,
                        cached_docs_dropdown,
                        cache_refresh_btn,
                        upstream_components,
                        upstream_components_vis,
                        add_upstream_btn,
                    ) = _create_settings_panel()

                    # Store the unpacked components in the global lists
                    schema_components
                    variant_components

                    schema_components_vis = gr.State(
                        [schema.row.visible for schema in schema_components]
                    )
                    variant_components_vis = gr.State(
                        [variant.row.visible for variant in variant_components]
                    )

        # --- Dataset Tab ---
        with gr.Tab("Load Test Set"):
            dataset_names = []

            dataset_dropdown = gr.Dropdown(
                label="Choose Dataset",
                choices=dataset_names,
                value=None,
                container=False,
                interactive=True,
            )

            with gr.Accordion(
                "Available Variables", open=False, elem_classes="gray-title"
            ):
                dataset_vars = gr.Markdown()

            gr.Markdown("#### Select rows to test:")

            with gr.Column(elem_classes="dataset-items-container"):
                with gr.Column(elem_classes="dataset-scroll-wrapper"):
                    # Header row
                    with gr.Row(elem_classes="header-row", visible=True) as header_row:
                        with gr.Column(
                            scale=0, min_width=40, elem_classes="table-checkbox"
                        ):
                            dataset_select_all = gr.Checkbox(
                                label="",
                                interactive=True,
                                value=False,
                                elem_classes=["custom-checkbox"],
                            )
                        dataset_header_cells = []
                        for i in range(settings.MAX_DATASET_COLUMNS):
                            with gr.Column(
                                elem_classes="header-cell", visible=False
                            ) as cell_column:
                                cell = gr.HTML("")
                                dataset_header_cells.append(
                                    DatasetRowCell(cell_column, cell)
                                )
                    # Table body
                    with gr.Column(elem_classes="dataset-table-body"):
                        # Data rows
                        dataset_item_rows = []

                        for i in range(settings.MAX_DATASET_ROWS):
                            with gr.Row(visible=False, elem_classes="table-row") as row:
                                item_id = gr.HTML(visible=False)
                                with gr.Column(
                                    scale=0, min_width=40, elem_classes="table-checkbox"
                                ):
                                    checkbox = gr.Checkbox(
                                        label="",
                                        interactive=True,
                                        value=False,
                                        elem_classes=["custom-checkbox"],
                                    )

                                row_cells = []
                                for j in range(settings.MAX_DATASET_COLUMNS):
                                    with gr.Column(
                                        elem_classes="table-cell", visible=False
                                    ) as cell_column:
                                        cell = gr.HTML("")
                                        row_cells.append(
                                            DatasetRowCell(cell_column, cell)
                                        )
                                dataset_item_rows.append(
                                    DatasetRow(row, checkbox, item_id, row_cells)
                                )

                        dataset_item_row_vis = gr.State(
                            [r.row.visible for r in dataset_item_rows]
                        )

            run_tests_btn = gr.Button("Run Tests", variant="primary", size="sm")

            with gr.Row():
                with gr.Column():
                    run_dataset_msg = gr.Markdown("")
                    run_dataset_output = gr.DataFrame(
                        visible=True,
                        headers=["Input", "Output"],
                        datatype=["markdown", "markdown"],
                        label="Results DataFrame",
                        wrap=True,
                        value=[["", ""]],  # Start empty
                        elem_classes=["output-dataframe"],
                    )

    return {
        "project_dropdown": project_dropdown,
        "prompt_dropdown": prompt_dropdown,
        "error_dialog": error_dialog,
        "error_message": error_message,
        "run_btn": run_btn,
        "message_group": message_group,
        "prompt_component": prompt_component,
        "message_components": message_components,
        "message_components_vis": message_components_vis,
        "add_message_btn": add_message_btn,
        "run_prompt_output": run_prompt_output,
        "dataset_dropdown": dataset_dropdown,
        "dataset_select_all": dataset_select_all,
        "dataset_header_cells": dataset_header_cells,
        "dataset_item_rows": dataset_item_rows,
        "dataset_item_row_vis": dataset_item_row_vis,
        "dataset_vars": dataset_vars,
        "run_dataset_msg": run_dataset_msg,
        "run_dataset_output": run_dataset_output,
        "run_tests_btn": run_tests_btn,
        "provider_dropdown": provider_dropdown,
        "model_dropdown": model_dropdown,
        "temperature_slider": temperature_slider,
        "max_tokens_slider": max_tokens_slider,
        "schema_components": schema_components,
        "add_schema_btn": add_schema_btn,
        "variant_components": variant_components,
        "schema_components_vis": schema_components_vis,
        "variant_components_vis": variant_components_vis,
        "cached_docs_dropdown": cached_docs_dropdown,
        "cache_refresh_btn": cache_refresh_btn,
        "upstream_components": upstream_components,
        "upstream_components_vis": upstream_components_vis,
        "add_upstream_btn": add_upstream_btn,
    }


def _create_message_row(index=0, visible=True):
    """Creates UI components for a single message row with delete/reorder."""
    textarea_wrapper_id = f"message_content_{index}"
    with gr.Row(
        elem_classes=["message-row", "mb-2", "items-start", "gap-2"], visible=visible
    ) as row:
        with gr.Column(scale=10, elem_classes=["bg-white", "p-2", "rounded-md"]):
            role = gr.Dropdown(
                choices=[
                    ("🧠 System", "system"),
                    ("👤 User", "user"),
                    ("💬 Assistant", "assistant"),
                ],
                value="system" if index == 0 else "user",
                label=None,
                container=False,
                interactive=True,
                scale=1,
                elem_id=f"chat_prompt_role_{index}",
            )
            message_content = gr.TextArea(
                value="",
                placeholder="Example: Compare {{metric1}} and {{metric2}} for {{time_period}}",
                label=None,
                show_label=False,
                lines=3,
                container=False,
                interactive=True,
                elem_id=textarea_wrapper_id,
                elem_classes=[
                    "prose",
                    "max-w-none",
                    "min-h-[24px]",
                    "p-2",
                    "rounded-md",
                    "bg-white",
                    "border border-gray-300",
                ],
            )
            labels_row = gr.HTML(
                elem_id=f"labels_row_{index}"
            )  # Renders the interactive labels
        with gr.Column(
            scale=1,
            min_width=100,
            elem_classes="flex flex-col items-center justify-start pt-1",
        ):  # Adjusted width
            up_btn = gr.Button(
                "↑ Move Up", size="sm", elem_classes=["reorder-btn", "mb-1 w-full"]
            )
            down_btn = gr.Button(
                "↓ Move Down", size="sm", elem_classes=["reorder-btn", "mb-1 w-full"]
            )
            delete_btn = gr.Button(
                "✕ Remove", size="sm", elem_classes=["delete-btn", "mb-1 w-full"]
            )  # Shorter text
    return ChatPrompt(
        row=row,
        role=role,
        content=message_content,
        labels=labels_row,
        up_btn=up_btn,
        down_btn=down_btn,
        delete_btn=delete_btn,
    )


def _create_settings_panel():
    """Creates the UI components for the settings panel and returns them."""

    def create_schema_row(index=0, visible=True):
        """Creates UI components for a single schema row with delete."""
        with gr.Row(
            elem_classes=["schema-row", "mb-2", "items-center", "gap-2"],
            visible=visible,
        ) as row:
            key = gr.TextArea(
                placeholder="Key",
                label=None,
                lines=1,
                container=False,
                interactive=True,
                scale=5,
                elem_classes="border border-gray-300",
            )
            value = gr.TextArea(
                placeholder="Value",
                label=None,
                lines=1,
                container=False,
                interactive=True,
                scale=5,
                elem_classes="border border-gray-300",
            )
            delete_btn = gr.Button(
                "- Remove Schema Row",
                size="sm",
                scale=1,
                elem_classes=["delete-btn", "text-red-500 hover:text-red-700"],
            )
        return SchemaRow(row=row, key=key, value=value, delete_btn=delete_btn)

    def create_variant_row(index=0, visible=False):
        """Creates UI components for a single variant row."""
        with gr.Row(
            elem_classes=["variant-row", "mb-2", "items-center", "gap-2"],
            visible=visible,
        ) as row:
            key = gr.HTML(
                value="",
                elem_id=f"variant_key_{index}",
                elem_classes="variant-key",
            )
            value = gr.TextArea(
                placeholder="Value",
                label=None,
                show_label=False,
                lines=3,
                container=False,
                interactive=True,
                scale=2,
                elem_id=f"variant_desc_{index}",
                elem_classes="border border-gray-300",
            )
        return VariantRow(row=row, key=key, value=value)

    def create_upstream_prompt_row(index=0, visible=False):
        """Creates UI components for a single upstream prompt row."""
        with gr.Row(
            elem_classes=[
                "upstream-row",
                "mb-2",
                "items-center",
                "gap-2",
                "p-3",
                "border",
                "border-gray-200",
                "rounded-md",
                "bg-gray-50",
            ],
            visible=visible,
        ) as row:
            with gr.Column(scale=10):
                with gr.Row():
                    prompt_dropdown = gr.Dropdown(
                        choices=[],  # Will be populated dynamically
                        value=None,
                        label="Prompt",
                        container=True,
                        interactive=True,
                        scale=1,
                        elem_id=f"upstream_prompt_{index}",
                    )
                    output_dropdown = gr.Dropdown(
                        choices=[("Latest", "latest")],  # Default option
                        value="latest",
                        label="Output",
                        container=True,
                        interactive=True,
                        scale=1,
                        elem_id=f"upstream_output_{index}",
                    )

                variable_name = gr.HTML(
                    value=f"<div class='text-sm text-slate-600 mt-1'>Maps to: <code>{{{{upstream_{index + 1}}}}}</code></div>",
                    elem_classes=["variable-mapping"],
                )

            with gr.Column(scale=1, min_width=80):
                delete_btn = gr.Button(
                    "✕",
                    size="sm",
                    elem_classes=[
                        "delete-btn",
                        "text-red-500",
                        "hover:text-red-700",
                        "w-full",
                    ],
                    elem_id=f"delete_upstream_{index}",
                )

        return UpstreamPromptRow(
            row=row,
            prompt_dropdown=prompt_dropdown,
            output_dropdown=output_dropdown,
            variable_name=variable_name,
            delete_btn=delete_btn,
        )

    def create_upstream_prompts_section():
        """Creates the complete upstream prompts UI section."""

        with gr.Column(elem_classes=["upstream-prompts-section"]):
            gr.Markdown("### Upstream Prompts")

            upstream_group = gr.Column(elem_id="upstream_group")
            with upstream_group:
                upstream_components = [
                    create_upstream_prompt_row(i, visible=False)
                    for i in range(settings.MAX_UPSTREAM_PROMPTS)
                ]

                with gr.Row(elem_classes=["mb-4"]):
                    add_upstream_btn = gr.Button(
                        "+ Add Upstream Prompt",
                        variant="secondary",
                        size="sm",
                        elem_classes=["add-upstream-btn"],
                    )

            upstream_components_vis = gr.State([False] * 5)

            return upstream_components, upstream_components_vis, add_upstream_btn

    with gr.Column(elem_classes="settings-panel"):
        with gr.Tabs():
            with gr.Tab("Model"):
                gr.Markdown("### Model Settings")
                with gr.Row():
                    provider_dropdown = gr.Dropdown(
                        choices=["Google"],  # "OpenAI", "Anthropic", "Meta",
                        value="Google",
                        label="Provider",
                        container=True,
                        interactive=True,
                        scale=1,
                    )
                    model_dropdown = gr.Dropdown(
                        choices=MODEL_CHOICES,
                        value="gemini-1.5-flash-002",
                        label="Model",
                        container=True,
                        interactive=True,
                        scale=1,
                    )
                with gr.Row():
                    temperature_slider = gr.Slider(
                        minimum=0.0,
                        maximum=2.0,
                        value=1.0,
                        step=0.1,
                        label="Temperature",
                        interactive=True,
                    )
                    max_tokens_slider = gr.Slider(
                        minimum=1,
                        maximum=8192,
                        value=2048,
                        step=1,
                        label="Max Tokens",
                        interactive=True,
                    )

                gr.Markdown("### Document Cache")
                with gr.Row(
                    equal_height=True,
                    elem_classes=["document-cache-row"],
                ):
                    cached_docs_dropdown = gr.Dropdown(
                        choices=[],
                        value=None,
                        label="Select Document",
                        interactive=True,
                        container=False,
                        # multiselect=True,
                        scale=3,  # Increased from 8 to 9 for more dropdown space
                        elem_classes=["cached-docs-dropdown"],
                    )
                    with gr.Column(
                        scale=1,
                        elem_classes=["refresh-button-container"],
                    ):
                        cache_refresh_btn = gr.Button(
                            "🔄",  # Shortened to just the icon to make button smaller
                            variant="secondary",
                            size="sm",
                        )

                cache_btn = gr.Button(
                    "🗂️ Manage Cache",
                    variant="secondary",
                    size="sm",
                    elem_classes=["gray-button"],
                )

                cache_btn.click(
                    fn=None,
                    js="() => { window.open('/cag/?__theme=light', '_blank'); }",
                )

                gr.Markdown("### Schema")
                with gr.Column(elem_id="schema_group"):
                    schema_components = [
                        create_schema_row(i, i < settings.INITIAL_SCHEMA_ROWS)
                        for i in range(settings.MAX_SCHEMA_ROWS)
                    ]
                    with gr.Row(elem_classes=["mb-4"]):
                        add_schema_btn = gr.Button(
                            "+ Add Schema", variant="secondary", size="sm"
                        )

            with gr.Tab("Variables"):
                gr.Markdown("### Variables")
                gr.Markdown(
                    "Variables (`{{var}}`) detected in messages appear here.",
                    elem_classes=["text-sm", "text-slate-500", "mb-2"],
                )
                with gr.Row(elem_classes=["mb-1 text-sm font-medium text-slate-600"]):
                    with gr.Column(scale=4):
                        gr.Markdown(
                            "Remove variables by deleting the (`{{var}}`) tags in your message."
                        )
                variant_group = gr.Column(elem_id="variant_group")
                with variant_group:
                    variant_components = [
                        create_variant_row(index=i, visible=False)
                        for i in range(settings.MAX_VARIANT_ROWS)
                    ]

            with gr.Tab("Dependencies"):
                upstream_components, upstream_components_vis, add_upstream_btn = (
                    create_upstream_prompts_section()
                )

    return (
        provider_dropdown,
        model_dropdown,
        temperature_slider,
        max_tokens_slider,
        schema_components,
        add_schema_btn,
        variant_components,
        cached_docs_dropdown,
        cache_refresh_btn,
        upstream_components,
        upstream_components_vis,
        add_upstream_btn,
    )
