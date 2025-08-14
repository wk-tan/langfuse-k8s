import gradio as gr
from langfuse_k8s.playground.handlers.common import (
    unpack_list_by_sizes,
    update_variants_from_all_messages,
)
from langfuse_k8s.playground.helper.cag import cache_manager
from langfuse_k8s.playground.ui.constants import (
    ERROR_HTML_TEMPLATE,
    SUCCESS_HTML_TEMPLATE,
)
from langfuse_k8s.settings.core import PromptPlaygroundSettings

settings = PromptPlaygroundSettings()  # pyright: ignore


def _setup_cache_panel_ui(ui_components):
    """
    Registers Gradio event handlers for loading dataset items.

    Sets up listeners for changes on the dataset selector dropdown and the
    'select all' checkbox for the dataset table.

    Args:
        ui_components: A dictionary containing relevant Gradio UI components.
    """

    cached_docs_dropdown = ui_components["cached_docs_dropdown"]
    cache_refresh_btn = ui_components["cache_refresh_btn"]
    model_dropdown = ui_components["model_dropdown"]
    error_message = ui_components["error_message"]
    error_dialog = ui_components["error_dialog"]

    def load_cache_list():
        """
        List documents in GCS
        """
        caches = cache_manager.cag_client.caches.list()
        cache_names = []

        if caches:
            cache_names = [
                (
                    f"{c.name.split('/')[-1]}|{c.display_name.split('/')[-1]}",  # pyright: ignore
                    f"{c.name}",
                )
                for c in caches
            ] + [("", "")]

        return gr.Dropdown(choices=cache_names, value=None)

    cache_refresh_btn.click(
        fn=load_cache_list, inputs=[], outputs=cached_docs_dropdown, api_name=False
    )

    def load_cache_model(cached_docs_dropdown, model_dropdown):
        cag_error_update = gr.update(value="")
        cag_error_vis = gr.update(visible=False)

        try:
            if cached_docs_dropdown == "" or cached_docs_dropdown is None:
                model_dropdown = gr.update(interactive=True)

            else:
                cache_info = cache_manager.cag_client.caches.get(
                    name=cached_docs_dropdown
                )

                cache_model = cache_info.model.split("/")[-1]  # pyright: ignore
                print(cache_model, model_dropdown)
                model_dropdown = gr.update(interactive=False)

                if model_dropdown != cache_model:
                    model_dropdown = gr.update(
                        value=cache_model,
                        interactive=False,
                    )
                    cag_error_update = gr.update(
                        value=SUCCESS_HTML_TEMPLATE.format(
                            success_message=f"Setting the Model to {cache_model} to match the cache model."
                        )
                    )
                    cag_error_vis = gr.update(visible=True)

        except Exception as e:
            cag_error_update = gr.update(
                value=ERROR_HTML_TEMPLATE.format(error_message=e)
            )
            cag_error_vis = gr.update(visible=True)

        return (
            model_dropdown,
            cag_error_update,
            cag_error_vis,
        )

    cached_docs_dropdown.change(
        fn=load_cache_model,
        inputs=[cached_docs_dropdown, model_dropdown],
        outputs=[model_dropdown, error_message, error_dialog],
        api_name=False,
    )


def _setup_variant_panel_ui(ui_components):
    """Sets up Gradio event handlers for the variant input panel.

    Connects input events from the text prompt and chat message content boxes
    to update the list of detected template variables (variants) dynamically.

    Args:
        ui_components: A dictionary containing relevant Gradio UI components.
    """
    prompt_component = ui_components["prompt_component"]
    message_components = ui_components["message_components"]

    variant_components = ui_components["variant_components"]
    variant_components_vis = ui_components["variant_components_vis"]

    def update_chat_prompt_variants(*args):
        """Callback to update variants based on chat message inputs.

        Extracts variables from all message content fields and updates the
        variant UI components using `update_variants_from_all_messages`.

        Args:
            *args: Flattened list containing message contents, variant keys,
                   variant values, and variant visibility state.

        Returns:
            A list of Gradio update objects for variant keys, values, and
            visibility.
        """
        msg_contents, var_keys, var_values = unpack_list_by_sizes(
            args[:-1],
            sizes=[
                settings.MAX_MESSAGE_ROWS,
                settings.MAX_VARIANT_ROWS,
                settings.MAX_VARIANT_ROWS,
            ],
        )

        var_vis = args[-1]
        var_keys, var_values, var_vis = update_variants_from_all_messages(
            msg_contents, var_keys, var_values, var_vis
        )
        return var_keys + var_values + [var_vis]

    def update_text_prompt_variants(text, *args):
        """Callback to update variants based on the text prompt input.

        Extracts variables from the main text prompt field and updates the
        variant UI components using `update_variants_from_all_messages`.

        Args:
            text: The content of the text prompt input field.
            *args: Flattened list containing variant keys, variant values,
                   and variant visibility state.

        Returns:
            A list of Gradio update objects for variant keys, values, and
            visibility.
        """
        var_keys, var_values = unpack_list_by_sizes(
            args[:-1],
            sizes=[
                settings.MAX_VARIANT_ROWS,
                settings.MAX_VARIANT_ROWS,
            ],
        )

        var_vis = args[-1]

        var_keys, var_values, var_vis = update_variants_from_all_messages(
            [text], var_keys, var_values, var_vis
        )
        return var_keys + var_values + [var_vis]

    variant_keys = [vc.key for vc in variant_components]
    variant_values = [vs.value for vs in variant_components]

    prompt_component.text.input(
        fn=update_text_prompt_variants,
        inputs=[prompt_component.text]
        + variant_keys
        + variant_values
        + [variant_components_vis],
        outputs=variant_keys + variant_values + [variant_components_vis],
        api_name=False,
    ).then(
        fn=lambda visibility: [gr.update(visible=v) for v in visibility],
        inputs=[variant_components_vis],
        outputs=[variant.row for variant in variant_components],
    )

    for i, msg in enumerate(message_components):
        msg.content.input(
            fn=update_chat_prompt_variants,
            inputs=[m.content for m in message_components]
            + variant_keys
            + variant_values
            + [variant_components_vis],
            outputs=variant_keys + variant_values + [variant_components_vis],
            api_name=False,
        ).then(
            fn=lambda visibility: [gr.update(visible=v) for v in visibility],
            inputs=[variant_components_vis],
            outputs=[variant.row for variant in variant_components],
        )


def _setup_prompt_panel_ui(ui_components):  # UI
    add_message_btn = ui_components["add_message_btn"]
    message_components = ui_components["message_components"]
    message_components_vis = ui_components["message_components_vis"]

    def add_row_ui(visibility_states):
        """Generic function to make the next hidden row visible."""
        for i, v in enumerate(visibility_states):
            if not v:
                visibility_states[i] = True
                break

        return visibility_states

    add_message_btn.click(
        fn=add_row_ui,
        inputs=[message_components_vis],
        outputs=[message_components_vis],
        api_name=False,
    ).then(
        fn=lambda visibility: [gr.update(visible=v) for v in visibility],
        inputs=[message_components_vis],
        outputs=[msg.row for msg in message_components],
    )

    def delete_row_ui(index, visibility_states):
        """Generic function to hide a row and update state."""
        if 0 <= index < len(visibility_states):
            visibility_states[index] = False
            return visibility_states
        else:
            return visibility_states

    # Delete buttons
    for i, msg in enumerate(message_components):
        if i == 0:
            continue
        msg.delete_btn.click(
            fn=lambda states, index=i: (
                gr.update(visible=False),
                gr.update(value="User"),
                gr.update(value=""),
                gr.update(value=""),
                delete_row_ui(index, states),
            ),
            inputs=[message_components_vis],
            outputs=[
                msg.row,
                msg.role,
                msg.content,
                msg.labels,
                message_components_vis,
            ],
            api_name=False,
        )

    def swap_message_row(msg_roles, msg_contents):
        return [gr.update(value=v) for v in msg_roles[::-1] + msg_contents[::-1]]

    for i, msg in enumerate(message_components):
        if i != 0:
            inputs_outputs = [
                message_components[i - 1].role,
                message_components[i].role,
                message_components[i - 1].content,
                message_components[i].content,
            ]
            msg.up_btn.click(
                fn=lambda *vals: swap_message_row(vals[:2], vals[2:]),
                inputs=inputs_outputs,
                outputs=inputs_outputs,
                show_progress="hidden",
                api_name=False,
            )

        if i != len(message_components) - 1:
            inputs_outputs = [
                message_components[i].role,
                message_components[i + 1].role,
                message_components[i].content,
                message_components[i + 1].content,
            ]

            msg.down_btn.click(
                fn=lambda *vals: swap_message_row(vals[:2], vals[2:]),
                inputs=inputs_outputs,
                outputs=inputs_outputs,
                show_progress="hidden",
                api_name=False,
            )


def _setup_schema_panel_ui(ui_components):
    add_schema_btn = ui_components["add_schema_btn"]
    schema_components = ui_components["schema_components"]
    schema_components_vis = ui_components["schema_components_vis"]

    def add_row_ui(visibility_states):
        """Generic function to make the next hidden row visible."""
        for i, v in enumerate(visibility_states):
            if not v:
                visibility_states[i] = True
                break

        return visibility_states

    add_schema_btn.click(
        fn=add_row_ui,
        inputs=[schema_components_vis],
        outputs=[schema_components_vis],
        api_name=False,
    ).then(
        fn=lambda visibility: [gr.update(visible=v) for v in visibility],
        inputs=[schema_components_vis],
        outputs=[schema.row for schema in schema_components],
    )

    def delete_row_ui(index, visibility_states):
        """Generic function to hide a row and update state."""
        if 0 <= index < len(visibility_states):
            visibility_states[index] = False
            return visibility_states
        else:
            return visibility_states

    # Delete buttons
    for i, schema in enumerate(schema_components):
        schema.delete_btn.click(
            fn=lambda states, index=i: (
                gr.update(visible=False),
                gr.update(value=""),
                gr.update(value=""),
                delete_row_ui(index, states),
            ),
            inputs=[schema_components_vis],
            outputs=[
                schema.row,
                schema.key,
                schema.value,
                schema_components_vis,
            ],
            api_name=False,
        )


def _setup_upstream_panel_ui(ui_components):
    """Sets up Gradio event handlers for the upstream prompts panel.

    Handles add/delete operations for upstream prompt rows and manages
    visibility state similar to other panel components.

    Args:
        ui_components: A dictionary containing relevant Gradio UI components.
    """
    add_upstream_btn = ui_components["add_upstream_btn"]
    upstream_components = ui_components["upstream_components"]
    upstream_components_vis = ui_components["upstream_components_vis"]

    def add_row_ui(visibility_states):
        """Generic function to make the next hidden row visible."""
        for i, v in enumerate(visibility_states):
            if not v:
                visibility_states[i] = True
                break
        return visibility_states

    add_upstream_btn.click(
        fn=add_row_ui,
        inputs=[upstream_components_vis],
        outputs=[upstream_components_vis],
        api_name=False,
    ).then(
        fn=lambda visibility: [gr.update(visible=v) for v in visibility],
        inputs=[upstream_components_vis],
        outputs=[upstream.row for upstream in upstream_components],
    )

    def delete_row_ui(index, visibility_states):
        """Generic function to hide a row and update state."""
        if 0 <= index < len(visibility_states):
            visibility_states[index] = False
            return visibility_states
        else:
            return visibility_states

    # Delete buttons
    for i, upstream in enumerate(upstream_components):
        upstream.delete_btn.click(
            fn=lambda states, index=i: (
                gr.update(visible=False),
                gr.update(value=None),  # Reset prompt dropdown
                gr.update(value=None),  # Reset output dropdown
                gr.update(
                    value=f"<div class='text-sm text-slate-600 mt-1'>Maps to: <code>{{{{upstream_{index + 1}}}}}</code></div>"
                ),  # Reset variable name
                delete_row_ui(index, states),
            ),
            inputs=[upstream_components_vis],
            outputs=[
                upstream.row,
                upstream.prompt_dropdown,
                upstream.output_dropdown,
                upstream.variable_name,
                upstream_components_vis,
            ],
            api_name=False,
        )


def register_prompt_ui_callbacks(ui_components):
    _setup_variant_panel_ui(ui_components)
    _setup_prompt_panel_ui(ui_components)
    _setup_schema_panel_ui(ui_components)
    _setup_cache_panel_ui(ui_components)
    _setup_upstream_panel_ui(ui_components)
