import traceback

import gradio as gr
from langfuse.model import TextPromptClient
from langfuse_k8s.langfuse.client import get_langfuse_client
from langfuse_k8s.langfuse.core import (
    compile_prompt,
    create_prompt_version_if_updated,
    get_trace_output,
    get_traces,
    list_prompts,
)
from langfuse_k8s.playground.handlers.common import (
    disable_variant_keys_if_upstream,
    format_upstream_prompt_var_name,
    reformat_to_pretty_markdown,
    run_llm_wrapper,
    unpack_list_by_sizes,
    update_variants_from_all_messages,
)
from langfuse_k8s.playground.helper.cag import cache_manager
from langfuse_k8s.playground.ui.constants import ERROR_HTML_TEMPLATE, INFO_HTML_TEMPLATE
from langfuse_k8s.settings.core import PromptPlaygroundSettings

settings = PromptPlaygroundSettings()  # pyright: ignore


def _initiate_prompt_ui_updates():
    """Generates Gradio updates for initial prompt-related UI elements."""
    # Reset prompt text/messages
    prompt_txt_update = gr.update(value="")
    prompt_box_vis = gr.update(visible=False)
    msg_role_updates = [
        gr.update(value="system" if i == 0 else "user")
        for i in range(settings.MAX_MESSAGE_ROWS)
    ]
    msg_content_updates = [
        gr.update(value="") for _ in range(settings.MAX_MESSAGE_ROWS)
    ]
    message_vis = [
        i < settings.INITIAL_MESSAGE_ROWS for i in range(settings.MAX_MESSAGE_ROWS)
    ]
    add_button_vis = gr.update(visible=True)

    # Reset variants
    var_keys_updates = [gr.update(value="") for _ in range(settings.MAX_VARIANT_ROWS)]
    var_values_updates = [gr.update(value="") for _ in range(settings.MAX_VARIANT_ROWS)]
    var_vis_update = [False] * settings.MAX_VARIANT_ROWS

    # Reset model settings (optional, but good for consistency)
    provider_update = gr.update(value="Google")  # Default provider
    model_update = gr.update(value="gemini-1.5-pro-002")
    temperature_update = gr.update(value=1.0)
    max_tokens_update = gr.update(value=2048)

    # Reset schemas
    schema_keys_updates = [gr.update(value="") for _ in range(settings.MAX_SCHEMA_ROWS)]
    schema_values_updates = [
        gr.update(value="") for _ in range(settings.MAX_SCHEMA_ROWS)
    ]
    schema_vis = [
        i < settings.INITIAL_SCHEMA_ROWS for i in range(settings.MAX_SCHEMA_ROWS)
    ]

    # Reset error message for prompt loading
    prompt_load_error_update = gr.update(value="")
    prompt_load_error_vis = gr.update(visible=False)

    cached_docs_updates = gr.update(value=None, choices=cache_manager.get_cache_list())
    uptream_prompts_name_updates = [
        gr.Dropdown(choices=[], value=None)
    ] * settings.MAX_UPSTREAM_PROMPTS
    upstream_prompt_output_updates = [
        gr.Dropdown(choices=[], value=None)
        for _ in range(settings.MAX_UPSTREAM_PROMPTS)
    ]
    upstream_vis = [False] * settings.MAX_UPSTREAM_PROMPTS

    return (
        prompt_txt_update,
        prompt_box_vis,
        add_button_vis,
        msg_role_updates,
        msg_content_updates,
        message_vis,
        var_keys_updates,
        var_values_updates,
        var_vis_update,
        provider_update,
        model_update,
        temperature_update,
        max_tokens_update,
        schema_keys_updates,
        schema_values_updates,
        schema_vis,
        prompt_load_error_update,  # Added error update
        prompt_load_error_vis,
        cached_docs_updates,
        uptream_prompts_name_updates,
        upstream_prompt_output_updates,
        upstream_vis,
    )


def _load_prompt_contents(
    project_name, prompt_name, message_vis, var_vis, schema_vis, *args
):
    """
    Handles the UI updates when a different prompt is selected.

    Fetches the selected prompt ('latest' version) from Langfuse, extracts its
    content, configuration, variables, and schemas. Updates the UI accordingly.
    Handles errors if the prompt cannot be fetched.

    Fetches the selected prompt ('latest' version) from Langfuse, extracts its
    content (text or chat messages), configuration (model, provider, params),
    variables, and schemas. Then, generates Gradio update objects to populate
    the corresponding UI elements (prompt text/messages, variants, schemas,
    model settings).

    Args:
        prompt_name: The name of the selected Langfuse prompt.
        message_vis: Current visibility list for message rows.
        var_vis: Current visibility list for variant rows.
        schema_vis: Current visibility list for schema rows.
        *args: Flattened list containing current variant keys and values.

    Returns:
        A list of Gradio update objects for various UI components, including
        prompt text/messages, visibility flags, variant keys/values, model
        settings, schema keys/values, and a prompt loading error message.
    """
    (
        prompt_txt_update,
        prompt_box_vis,
        add_button_vis,
        msg_role_updates,
        msg_content_updates,
        message_vis,
        var_keys_updates,
        var_values_updates,
        var_vis_update,
        provider_update,
        model_update,
        temperature_update,
        max_tokens_update,
        schema_keys_updates,
        schema_values_updates,
        schema_vis,
        prompt_load_error_update,
        prompt_load_error_vis,
        cached_docs_updates,
        upstream_prompt_name_updates,
        upstream_prompt_output_updates,
        upstream_vis,
    ) = _initiate_prompt_ui_updates()

    try:
        if not project_name:
            raise Exception("No project selected. Please select a project to proceed.")

        project_config = settings.get_langfuse_config()[project_name]
        langfuse_client = get_langfuse_client(project_name, project_config)

        if prompt_name:
            var_keys, var_values = unpack_list_by_sizes(
                args, sizes=[settings.MAX_VARIANT_ROWS, settings.MAX_VARIANT_ROWS]
            )

            prompt = langfuse_client.get_prompt(
                prompt_name, label="latest", cache_ttl_seconds=0
            )

            prompt_data = prompt.prompt
            prompt_config = prompt.config

            provider_update = gr.update(value=prompt_config.get("provider", "Google"))
            model_update = gr.update(
                value=prompt_config.get("model", "gemini-1.5-pro-002")
            )
            temperature_update = gr.update(
                value=prompt_config.get("parameters", {}).get("temperature", 1.0)
            )
            max_tokens_update = gr.update(
                value=prompt_config.get("parameters", {}).get("max_output_tokens", 2048)
            )
            cache_name = prompt_config.get("cached_content", None)
            if cache_name:
                cache = cache_manager.get_cache(cache_name)
                if cache:
                    cached_docs_updates = gr.update(
                        value=cache_name, choices=cache_manager.get_cache_list()
                    )
                else:
                    prompt_load_error_update = gr.update(
                        value=INFO_HTML_TEMPLATE.format(
                            info_message="Cache not found or expired. Kindly recreate and refresh the page."
                        ),
                        visible=True,
                    )
                    prompt_load_error_vis = gr.update(visible=True)

            prompts = list_prompts(langfuse_client)
            upstream_prompt_choices = [p for p in prompts if p != prompt_name]

            if prompt_config.get("upstream_prompts"):
                upstream_idx = 0
                for i, row in enumerate(prompt_config["upstream_prompts"]):
                    if i < settings.MAX_UPSTREAM_PROMPTS:
                        upstream_prompt_name_updates[i] = gr.Dropdown(
                            choices=upstream_prompt_choices, value=row["prompt_name"]
                        )
                        upstream_prompt_output_traces = get_traces(
                            langfuse_client, row["prompt_name"]
                        )
                        if row["trace_id"] in upstream_prompt_output_traces:
                            output_trace_id = row["trace_id"]
                        else:
                            output_trace_id = None
                        upstream_prompt_output_updates[i] = gr.Dropdown(
                            choices=upstream_prompt_output_traces,
                            value=output_trace_id,
                        )
                        upstream_vis[i] = True
                        upstream_idx = i + 1  # Keep track of last used index + 1
                    else:
                        break  # Stop if we exceed max rows
                for j in range(upstream_idx, settings.MAX_UPSTREAM_PROMPTS):
                    upstream_prompt_name_updates[j] = gr.Dropdown(
                        choices=upstream_prompt_choices, value=None
                    )
                    upstream_vis[j] = False
            else:
                upstream_prompt_name_updates = [
                    gr.Dropdown(choices=upstream_prompt_choices, value=None)
                ] * settings.MAX_UPSTREAM_PROMPTS

            if isinstance(prompt, TextPromptClient):
                all_contents = [prompt_data]
                message_vis = [False] * settings.MAX_MESSAGE_ROWS
                prompt_txt_update = gr.update(value=prompt_data)
                prompt_box_vis = gr.update(visible=True)
                add_button_vis = gr.update(visible=False)
            else:  # isinstance(prompt, ChatPromptClient):
                prompt_txt_update = gr.update(value="")  # Clear text prompt box
                prompt_box_vis = gr.update(visible=False)  # Hide text prompt box
                add_button_vis = gr.update(visible=True)  # Show add message button

                for i in range(settings.MAX_MESSAGE_ROWS):
                    if i < len(prompt_data):
                        msg = prompt_data[i]
                        # Add pyright ignores back
                        msg_role_updates[i] = gr.update(value=msg["role"])  # pyright: ignore
                        msg_content_updates[i] = gr.update(value=msg["content"])  # pyright: ignore
                        message_vis[i] = True
                    else:
                        # Keep default role/content but hide row
                        message_vis[i] = False
                # Add pyright ignore back
                all_contents = [msg["content"] for msg in prompt_data]  # pyright: ignore

            var_keys_updates, var_values_updates, var_vis_update = (
                update_variants_from_all_messages(
                    all_contents,
                    var_keys,
                    var_values,
                    var_vis,
                )
            )

            # TODO: var

            if prompt_config.get("schemas"):
                schema_idx = 0
                for i, (k, v) in enumerate(prompt_config["schemas"].items()):
                    if i < settings.MAX_SCHEMA_ROWS:
                        schema_keys_updates[i] = gr.update(value=k)
                        schema_values_updates[i] = gr.update(value=v)
                        schema_vis[i] = True
                        schema_idx = i + 1  # Keep track of last used index + 1
                    else:
                        break  # Stop if we exceed max rows
                # Hide remaining schema rows if fewer schemas than initial rows
                for j in range(schema_idx, settings.MAX_SCHEMA_ROWS):
                    schema_vis[j] = False

    except Exception as e:
        # --- Handle Exception ---
        traceback.print_exc()  # Log the full error for debugging
        error_message = f"Error loading prompt '{prompt_name}': {e}. It might have been deleted. Please refresh prompt list."
        prompt_load_error_update = gr.update(
            value=ERROR_HTML_TEMPLATE.format(error_message=error_message),
            visible=True,
        )
        prompt_load_error_vis = gr.update(visible=True)

    # Return all updates, including the error message update
    return (
        [prompt_txt_update]
        + [prompt_box_vis]
        + [add_button_vis]
        + msg_role_updates
        + msg_content_updates
        + [message_vis]
        + var_keys_updates
        + var_values_updates
        + [var_vis_update]
        + [provider_update]
        + [model_update]
        + [temperature_update]
        + [max_tokens_update]
        + schema_keys_updates
        + schema_values_updates
        + [schema_vis]
        + [prompt_load_error_update]
        + [prompt_load_error_vis]
        + [None]
        + [cached_docs_updates]
        + upstream_prompt_name_updates
        + upstream_prompt_output_updates
        + [upstream_vis]
    )


def register_load_prompt_handler(ui_components):
    """
    Registers Gradio event handlers for loading prompt details.

    Sets up a listener for changes on the prompt selector dropdown. When a
    prompt is selected, it triggers `_load_prompt_contents` to update the UI.
    It also includes `.then` clauses to update the visibility of message,
    variant, and schema rows based on the updated visibility lists.

    Args:
        ui_components: A dictionary containing relevant Gradio UI components.
    """
    project_dropdown = ui_components["project_dropdown"]

    prompt_component = ui_components["prompt_component"]

    message_components = ui_components["message_components"]
    message_components_vis = ui_components["message_components_vis"]
    add_message_btn = ui_components["add_message_btn"]

    variant_components = ui_components["variant_components"]
    variant_components_vis = ui_components["variant_components_vis"]
    prompt_dropdown = ui_components["prompt_dropdown"]
    run_prompt_output = ui_components["run_prompt_output"]
    provider_dropdown = ui_components["provider_dropdown"]
    model_dropdown = ui_components["model_dropdown"]
    temperature_slider = ui_components["temperature_slider"]
    max_tokens_slider = ui_components["max_tokens_slider"]
    schema_components = ui_components["schema_components"]
    schema_components_vis = ui_components["schema_components_vis"]
    # Assume you add this component to ui_components in layout.py
    prompt_load_error_component = ui_components["error_message"]
    prompt_load_error_vis = ui_components["error_dialog"]
    cached_docs_dropdown = ui_components["cached_docs_dropdown"]

    upstream_components = ui_components["upstream_components"]
    upstream_components_vis = ui_components["upstream_components_vis"]

    prompt_dropdown.change(
        fn=_load_prompt_contents,
        inputs=[project_dropdown, prompt_dropdown]
        + [message_components_vis]
        + [variant_components_vis]
        + [schema_components_vis]
        + [vc.key for vc in variant_components]
        + [vc.value for vc in variant_components],
        outputs=[prompt_component.text]
        + [prompt_component.row]
        + [add_message_btn]
        + [msg.role for msg in message_components]
        + [msg.content for msg in message_components]
        + [message_components_vis]
        + [vc.key for vc in variant_components]
        + [vc.value for vc in variant_components]
        + [variant_components_vis]
        + [provider_dropdown]
        + [model_dropdown]
        + [temperature_slider]
        + [max_tokens_slider]
        + [s.key for s in schema_components]
        + [s.value for s in schema_components]
        + [schema_components_vis]
        + [prompt_load_error_component]
        + [prompt_load_error_vis]
        + [run_prompt_output]
        + [cached_docs_dropdown]
        + [u.prompt_dropdown for u in upstream_components]
        + [u.output_dropdown for u in upstream_components]
        + [upstream_components_vis],
        api_name=False,
    ).then(
        fn=lambda visibility: [gr.update(visible=v) for v in visibility],
        inputs=[message_components_vis],
        outputs=[msg.row for msg in message_components],
    ).then(
        fn=lambda visibility: [gr.update(visible=v) for v in visibility],
        inputs=[variant_components_vis],
        outputs=[variant.row for variant in variant_components],
    ).then(
        fn=lambda visibility: [gr.update(visible=v) for v in visibility],
        inputs=[schema_components_vis],
        outputs=[schema.row for schema in schema_components],
    ).then(
        fn=lambda visibility: [gr.update(visible=v) for v in visibility],
        inputs=[upstream_components_vis],
        outputs=[upstream.row for upstream in upstream_components],
    )


def _run_prompt_with_variants(
    request: gr.Request,
    project_name,
    prompt_name,
    model,
    provider,
    temp,
    max_tokens,
    text_prompt,
    cached_docs_dropdown,
    *args,
):
    """
    Executes the selected prompt with the provided variants and configuration.

    Takes the current prompt details, model settings, variants, and schemas
    from the UI. It ensures a user is logged in and all required variant
    values are provided. It then creates/updates the prompt version in Langfuse,
    compiles the prompt with variants, runs the LLM via `run_llm_wrapper`,
    formats the output if schemas are defined, and returns the input/output
    pair for display. Handles and displays errors appropriately.

    Args:
        request: The Gradio request object containing session information.
        prompt_name: The name of the Langfuse prompt being run.
        model: The selected LLM model name.
        provider: The selected LLM provider name.
        temp: The selected temperature setting.
        max_tokens: The selected maximum output tokens setting.
        text_prompt: The raw text prompt content (if applicable).
        *args: Flattened list of UI component values including message contents/roles,
               variant keys/values, and schema keys/values.

    Returns:
        A tuple containing:
        - Gradio update for the output DataFrame, showing [input, output] or error.
        - Gradio update for the error message display (text and visibility).
    """
    user_email = request.session.get("user", {}).get("email") if request else None

    (
        contents,
        roles,
        var_keys,
        var_values,
        schema_keys,
        schema_values,
        upstream_prompt_names,
        upstream_output_ids,
    ) = unpack_list_by_sizes(
        args,
        sizes=[
            settings.MAX_MESSAGE_ROWS,
            settings.MAX_MESSAGE_ROWS,
            settings.MAX_VARIANT_ROWS,
            settings.MAX_VARIANT_ROWS,
            settings.MAX_SCHEMA_ROWS,
            settings.MAX_SCHEMA_ROWS,
            settings.MAX_UPSTREAM_PROMPTS,
            settings.MAX_UPSTREAM_PROMPTS,
        ],
    )

    chat_prompt = [
        {"role": role.strip(), "content": content.strip()}
        for role, content in zip(roles, contents)
        if role.strip() and content.strip()
    ]
    variants = {k: v for k, v in zip(var_keys, var_values) if k and k.strip()}
    schemas = {k: v for k, v in zip(schema_keys, schema_values) if k and k.strip()}

    # print("Chat prompt:", chat_prompt, "\nText prompt:", text_prompt)

    try:
        if not project_name:
            raise Exception("No project selected. Please select a project to proceed.")

        if not user_email:
            raise ValueError("User email not found in session.")

        project_config = settings.get_langfuse_config()[project_name]
        langfuse_client = get_langfuse_client(project_name, project_config)

        upstream_outputs = {
            format_upstream_prompt_var_name(k): get_trace_output(langfuse_client, v)
            for k, v in zip(upstream_prompt_names, upstream_output_ids)
            if k and k.strip()
        }
        variants.update(upstream_outputs)

        for k, v in variants.items():
            if k and not v:
                raise ValueError(
                    f"Missing value for variable '{k}'. Cannot format prompt without all variable values."
                )

        prompt_config = {
            "model": model,
            "provider": provider,
            "parameters": {"temperature": temp, "max_output_tokens": max_tokens},
            "schemas": schemas,
            "updated_by": user_email,
            "cached_content": cached_docs_dropdown,
            "upstream_prompts": [
                {"prompt_name": k, "trace_id": v}
                for k, v in zip(upstream_prompt_names, upstream_output_ids)
                if k and k.strip()
            ],
        }
        session_info = {
            "user_email": user_email,
            "session_id": request.session["session_id"],
        }
        prompt = create_prompt_version_if_updated(
            langfuse_client, prompt_name, text_prompt, chat_prompt, prompt_config
        )
        llm_input = compile_prompt(prompt, variants)
        cached_content = (
            None
            if cached_docs_dropdown == "" or cached_docs_dropdown is None
            else cached_docs_dropdown
        )
        llm_output = run_llm_wrapper(
            langfuse_client,
            prompt,
            variants,
            session_info=session_info,
            cached_content=cached_content,
        )
        if schemas:
            llm_output = reformat_to_pretty_markdown(llm_output)

        return (
            gr.update(value=[[llm_input, llm_output]]),
            gr.update(value=""),
            gr.update(visible=False),
        )

    except Exception as e:
        traceback.print_exc()
        chat_prompt = " ".join(
            [f"{role}: {content}" for role, content in zip(roles, contents) if content]
        )
        return (
            gr.update(
                value=[[f"Chat Prompt: {chat_prompt}\nText Prompt: {text_prompt}", ""]]
            ),
            gr.update(value=ERROR_HTML_TEMPLATE.format(error_message=e)),
            gr.update(visible=True),
        )


def register_run_prompt_handler(ui_components):
    """
    Registers the Gradio event handler for the 'Run' button.

    Connects the button's click event to the `_run_prompt_with_variants`
    function, passing all necessary UI component values (prompt selection,
    model settings, prompt content, variants, schemas) as inputs and updating
    the output DataFrame and error message display.

    Args:
        ui_components: A dictionary containing relevant Gradio UI components.
    """
    project_dropdown = ui_components["project_dropdown"]

    model_dropdown = ui_components["model_dropdown"]
    temperature_slider = ui_components["temperature_slider"]
    max_tokens_slider = ui_components["max_tokens_slider"]
    provider_dropdown = ui_components["provider_dropdown"]

    prompt_component = ui_components["prompt_component"]
    message_components = ui_components["message_components"]
    variant_components = ui_components["variant_components"]
    schema_components = ui_components["schema_components"]

    prompt_dropdown = ui_components["prompt_dropdown"]
    run_button = ui_components["run_btn"]

    run_prompt_output = ui_components["run_prompt_output"]
    error_message = ui_components["error_message"]
    error_dialog = ui_components["error_dialog"]

    cached_docs_dropdown = ui_components["cached_docs_dropdown"]

    upstream_components = ui_components["upstream_components"]

    run_button.click(
        fn=_run_prompt_with_variants,
        inputs=[
            project_dropdown,
            prompt_dropdown,
            model_dropdown,
            provider_dropdown,
            temperature_slider,
            max_tokens_slider,
            prompt_component.text,
            cached_docs_dropdown,
        ]
        + [m.content for m in message_components]
        + [m.role for m in message_components]
        + [v.key for v in variant_components]
        + [v.value for v in variant_components]
        + [s.key for s in schema_components]
        + [s.value for s in schema_components]
        + [u.prompt_dropdown for u in upstream_components]
        + [u.output_dropdown for u in upstream_components],
        outputs=[run_prompt_output, error_message, error_dialog],
        api_name=False,
    )


def register_upstream_prompt_handler(ui_components):
    project_dropdown = ui_components["project_dropdown"]

    upstream_components = ui_components["upstream_components"]
    variant_components = ui_components["variant_components"]

    def handle_upstream_prompt_change(project_name, upstream_prompt):
        """Update output dropdown choices when upstream prompt changes."""
        if upstream_prompt:
            project_config = settings.get_langfuse_config()[project_name]
            langfuse_client = get_langfuse_client(project_name, project_config)
            trace_ids = get_traces(langfuse_client, upstream_prompt)
            upstream_prompt_var_name = format_upstream_prompt_var_name(upstream_prompt)
            return gr.update(choices=trace_ids), gr.update(
                value=f"<div class='text-sm text-slate-600 mt-1'>Maps to: <code>{{{{{upstream_prompt_var_name}}}}}</code></div>"
            )
        else:
            return gr.update(choices=[], value=None), gr.update()

    for upstream in upstream_components:
        upstream.prompt_dropdown.change(
            fn=handle_upstream_prompt_change,
            inputs=[
                project_dropdown,
                upstream.prompt_dropdown,
            ],
            outputs=[
                upstream.output_dropdown,
                upstream.variable_name,
            ],
            api_name=False,
        ).then(
            fn=disable_variant_keys_if_upstream,
            inputs=[upstream.prompt_dropdown]
            + [v.key for v in variant_components]
            + [v.value for v in variant_components],
            outputs=[v.value for v in variant_components],
            api_name=False,
        )
