import gradio as gr
from langfuse_k8s.playground.handlers.common import (
    unpack_list_by_sizes,
    update_variants_from_all_messages,
)
from langfuse_k8s.settings.core import PromptPlaygroundSettings

settings = PromptPlaygroundSettings()  # pyright: ignore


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
        )


def register_prompt_ui_callbacks(ui_components):
    _setup_variant_panel_ui(ui_components)
    _setup_prompt_panel_ui(ui_components)
    _setup_schema_panel_ui(ui_components)
