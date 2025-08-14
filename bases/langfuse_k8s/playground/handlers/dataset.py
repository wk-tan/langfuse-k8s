import traceback

import gradio as gr
import pandas as pd

# from langfuse_k8s.gcp.logging.core import log_function_entry
from langfuse_k8s.langfuse.client import get_langfuse_client
from langfuse_k8s.langfuse.core import (
    compile_prompt,
    create_prompt_version_if_updated,
    get_trace_output,
)
from langfuse_k8s.playground.handlers.common import (
    format_upstream_prompt_var_name,
    format_variable_list,
    reformat_to_pretty_markdown,
    reorder_header_keys,
    run_llm_wrapper,
    unpack_list_by_sizes,
)
from langfuse_k8s.playground.ui.constants import ERROR_HTML_TEMPLATE
from langfuse_k8s.settings.core import PromptPlaygroundSettings

settings = PromptPlaygroundSettings()  # pyright: ignore


def _initiate_dataset_ui_updates():
    """Generates Gradio updates to clear the dataset table UI."""
    header_cell_updates = [
        gr.update(value="") for _ in range(settings.MAX_DATASET_COLUMNS)
    ]
    header_cell_vis_updates = [
        gr.update(visible=False) for _ in range(settings.MAX_DATASET_COLUMNS)
    ]
    row_vis = [False] * settings.MAX_DATASET_ROWS
    all_row_cell_updates = [
        gr.update(value="")
        for _ in range(settings.MAX_DATASET_ROWS * settings.MAX_DATASET_COLUMNS)
    ]
    all_row_cell_column_vis_updates = [
        gr.update(visible=False)
        for _ in range(settings.MAX_DATASET_ROWS * settings.MAX_DATASET_COLUMNS)
    ]
    ids_updates = [gr.update() for _ in range(settings.MAX_DATASET_ROWS)]
    row_checkbox_updates = [
        gr.update(value=False) for _ in range(settings.MAX_DATASET_ROWS)
    ]

    return (
        gr.update(value=False),
        gr.update(visible=False),
        row_vis,
        header_cell_updates,
        header_cell_vis_updates,
        row_checkbox_updates,
        all_row_cell_updates,
        all_row_cell_column_vis_updates,
        ids_updates,
    )


# @log_function_entry
def _load_dataset_items(project_name, dataset_name):
    """
    Loads items from a specified Langfuse dataset and prepares Gradio UI updates.

    Fetches dataset items, extracts all unique input keys to form headers,
    and generates Gradio update objects to populate the dataset table UI,
    including headers, row visibility, cell values, and item IDs.

    Args:
        name: The name of the Langfuse dataset to load.

    Returns:
        A list of Gradio update objects for various UI components related to
        the dataset table (select all checkbox, row visibility, header cells,
        row checkboxes, row cells, cell columns, item IDs). Returns updates
        to clear the table if dataset_name is None.
    """

    (
        dataset_select_all,
        dataset_vars,
        row_vis,
        header_cell_updates,
        header_cell_vis_updates,
        row_checkbox_updates,
        all_row_cell_updates,
        all_row_cell_column_vis_updates,
        ids_updates,
    ) = _initiate_dataset_ui_updates()

    try:
        if not project_name:
            raise Exception("No project selected. Please select a project to proceed.")

        project_config = settings.get_langfuse_config()[project_name]
        langfuse_client = get_langfuse_client(project_name, project_config)
        if dataset_name:
            dataset = langfuse_client.get_dataset(dataset_name)

            items_input = [item.input for item in dataset.items]
            item_ids = [item.id for item in dataset.items]
            all_keys = set()
            for item in items_input:
                all_keys.update(item.keys())
            header_keys = reorder_header_keys(list(all_keys))
            dataset_vars = gr.update(
                value=format_variable_list(header_keys), visible=True
            )

            for i in range(settings.MAX_DATASET_COLUMNS):
                if i < len(header_keys):
                    header_cell_updates[i] = gr.update(value=f"<b>{header_keys[i]}</b>")
                    header_cell_vis_updates[i] = gr.update(visible=True)
                else:
                    header_cell_updates[i] = gr.update(value="")
                    header_cell_vis_updates[i] = gr.update(visible=False)

            row_vis = [False] * settings.MAX_DATASET_ROWS
            all_row_cell_updates = []
            all_row_cell_column_vis_updates = []
            ids_updates = []

            for i in range(settings.MAX_DATASET_ROWS):
                row_cell_updates = []
                if i < len(items_input):
                    data = items_input[i]
                    row_vis[i] = True
                    ids_updates.append(gr.update(value=item_ids[i]))

                    for j in range(settings.MAX_DATASET_COLUMNS):
                        all_row_cell_column_vis_updates.append(
                            gr.update(visible=(j < len(header_keys)))
                        )
                        if j < len(header_keys):
                            key = header_keys[j]
                            value = data.get(key, "")
                            if (
                                isinstance(value, str)
                                and len(value) > settings.MAX_DATASET_ITEM_CHAR
                            ):
                                value = (
                                    value[: settings.MAX_DATASET_ITEM_CHAR] + " ... "
                                )
                            row_cell_updates.append(gr.update(value=f"{value}"))

                        else:
                            row_cell_updates.append(gr.update(value=""))

                else:
                    ids_updates.append(gr.update())
                    for j in range(settings.MAX_DATASET_COLUMNS):
                        all_row_cell_column_vis_updates.append(
                            gr.update(visible=(j < len(header_keys)))
                        )
                        row_cell_updates.append(gr.update(value=""))
                all_row_cell_updates.extend(row_cell_updates)

    except Exception as e:
        print(f"Error fetching dataset: {e}")

    return (
        [dataset_select_all, dataset_vars, row_vis]
        + header_cell_updates
        + header_cell_vis_updates
        + row_checkbox_updates
        + all_row_cell_updates
        + all_row_cell_column_vis_updates
        + ids_updates
    )


def _run_dataset_items(
    request: gr.Request,
    project_name,
    prompt_name,
    dataset_dropdown,
    model,
    provider,
    temp,
    max_tokens,
    text_prompt,
    cached_docs_dropdown,
    *args,
):
    """
    Runs selected Langfuse dataset items against a specified prompt configuration.

    Retrieves selected dataset items, compiles the prompt with item variables,
    executes the LLM via Langfuse for each item, observes the run, formats
    the output (including schema handling), and returns results in a DataFrame.

    Args:
        request: The Gradio request object containing session information.
        prompt_name: The name of the Langfuse prompt to use.
        dataset_dropdown: The name of the Langfuse dataset being used.
        model: The LLM model name.
        provider: The LLM provider name.
        temp: The temperature setting for the LLM.
        max_tokens: The maximum output tokens setting for the LLM.
        text_prompt: The raw text prompt content (if applicable).
        *args: A flattened list of Gradio UI component values, including message
               contents/roles, dataset row checkboxes/IDs, variant keys, and
               schema keys/values.

    Returns:
        A tuple containing:
        - A status message (string or Gradio HTML for errors).
        - A pandas DataFrame containing the input prompt and LLM output for
          each processed item, or None if an error occurred before processing.
    """
    user_email = request.session.get("user", {}).get("email") if request else None

    (
        contents,
        roles,
        checkbox_states,
        items_ids,
        var_keys,
        schema_keys,
        schema_values,
        upstream_prompt_names,
        upstream_output_ids,
    ) = unpack_list_by_sizes(
        args,
        sizes=[
            settings.MAX_MESSAGE_ROWS,
            settings.MAX_MESSAGE_ROWS,
            settings.MAX_DATASET_ROWS,
            settings.MAX_DATASET_ROWS,
            settings.MAX_VARIANT_ROWS,
            settings.MAX_SCHEMA_ROWS,
            settings.MAX_SCHEMA_ROWS,
            settings.MAX_UPSTREAM_PROMPTS,
            settings.MAX_UPSTREAM_PROMPTS,
        ],
    )

    selected_indices = [i for i, checked in enumerate(checkbox_states) if checked]
    var_keys = [v for v in var_keys if v]

    try:
        if not project_name:
            raise Exception("No project selected. Please select a project to proceed.")

        if not user_email:
            raise Exception("User email not found in session.")

        if not selected_indices:
            raise Exception("No rows selected. Please select a row to proceed")

        if not prompt_name:
            raise Exception("No prompt selected. Please select a prompt to proceed.")

        project_config = settings.get_langfuse_config()[project_name]
        langfuse_client = get_langfuse_client(project_name, project_config)

        chat_prompt = [
            {"role": role.strip(), "content": content.strip()}
            for role, content in zip(roles, contents)
            if role.strip() and content.strip()
        ]
        schemas = {k: v for k, v in zip(schema_keys, schema_values) if k and k.strip()}

        prompt_config = {
            "model": model,
            "provider": provider,
            "parameters": {"temperature": temp, "max_output_tokens": max_tokens},
            "schemas": schemas,
            "updated_by": user_email,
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

        df_list = []

        dataset = langfuse_client.get_dataset(dataset_dropdown)
        id_item_map = {item.id: item for item in dataset.items}

        if cached_docs_dropdown == "" or cached_docs_dropdown is None:
            cached_content = None
            cag_msg = ""
        else:
            cached_content = cached_docs_dropdown
            cag_msg = f" with knowledge base from {cached_docs_dropdown}"

        for i in selected_indices:
            item_id = items_ids[i]
            dataset_item = id_item_map[item_id]
            variables = dataset_item.input

            upstream_outputs = {
                format_upstream_prompt_var_name(k): get_trace_output(langfuse_client, v)
                for k, v in zip(upstream_prompt_names, upstream_output_ids)
                if k and k.strip()
            }
            variables.update(upstream_outputs)

            missing_key = set(var_keys) - set(variables.keys())

            if missing_key:
                return (
                    gr.HTML(
                        value=f'<div style="background-color: #fee2e2; border: 1px solid #ef4444; color: #b91c1c; padding: 0.75rem; border-radius: 0.375rem; font-weight: 500; margin: 0.5rem 0;">⚠️ Dataset items variables do not match prompt variables.\n Missing {missing_key}</div>'
                    ),
                    None,
                )

            formatted_prompt = compile_prompt(prompt, variables)

            with dataset_item.observe(
                run_name=f"experiment_{prompt.version}",
            ) as trace_id:
                try:
                    llm_output = run_llm_wrapper(
                        langfuse_client,
                        prompt,
                        variables,
                        session_info,
                        trace_id=trace_id,
                        cached_content=cached_content,
                    )
                    if schemas:
                        llm_output = reformat_to_pretty_markdown(llm_output)
                except Exception as e:
                    llm_output = f"Error during LLM execution: {e}"
                    print(f"Error during LLM execution: {e}")
                    traceback.print_exc()

            df_list.append(
                {
                    "Input": formatted_prompt,
                    "Output": llm_output,
                }
            )

        df = pd.DataFrame(df_list)

        message = f"✅ Selected {len(selected_indices)} rows for processing" + cag_msg
    except Exception as e:
        message = ERROR_HTML_TEMPLATE.format(error_message=e)
        df = None

    return message, df


def register_load_dataset_handler(ui_components):
    """
    Registers Gradio event handlers for loading dataset items.

    Sets up listeners for changes on the dataset selector dropdown and the
    'select all' checkbox for the dataset table.

    Args:
        ui_components: A dictionary containing relevant Gradio UI components.
    """
    project_dropdown = ui_components["project_dropdown"]
    dataset_dropdown = ui_components["dataset_dropdown"]

    dataset_select_all = ui_components["dataset_select_all"]
    dataset_header_cells = ui_components["dataset_header_cells"]
    dataset_item_rows = ui_components["dataset_item_rows"]
    dataset_item_row_vis = ui_components["dataset_item_row_vis"]
    dataset_vars = ui_components["dataset_vars"]

    dataset_dropdown.change(
        fn=_load_dataset_items,
        inputs=[project_dropdown, dataset_dropdown],
        outputs=[
            dataset_select_all,
            dataset_vars,
            dataset_item_row_vis,
        ]
        + [h.cell for h in dataset_header_cells]
        + [h.cell_column for h in dataset_header_cells]
        + [r.checkbox for r in dataset_item_rows]
        + [rc.cell for r in dataset_item_rows for rc in r.row_cells]
        + [rc.cell_column for r in dataset_item_rows for rc in r.row_cells]
        + [r.item_id for r in dataset_item_rows],
        api_name=False,
    ).then(
        fn=lambda visible: [gr.update(visible=v) for v in visible],
        inputs=dataset_item_row_vis,
        outputs=[r.row for r in dataset_item_rows],
    )

    dataset_select_all.change(
        fn=lambda sel, visible: [gr.update(value=sel & v) for v in visible],
        inputs=[dataset_select_all] + [dataset_item_row_vis],
        outputs=[r.checkbox for r in dataset_item_rows],
        api_name=False,
    )


def register_run_dataset_handler(ui_components):
    """
    Registers the Gradio event handler for running tests on dataset items.

    Connects the 'Run Tests' button's click event to the `_run_dataset_items`
    function, passing all necessary UI component values as inputs.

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

    prompt_dropdown = ui_components["prompt_dropdown"]
    dataset_dropdown = ui_components["dataset_dropdown"]

    dataset_item_rows = ui_components["dataset_item_rows"]

    variant_components = ui_components["variant_components"]
    schema_components = ui_components["schema_components"]

    run_tests_btn = ui_components["run_tests_btn"]
    run_dataset_msg = ui_components["run_dataset_msg"]
    run_dataset_output = ui_components["run_dataset_output"]
    cached_docs_dropdown = ui_components["cached_docs_dropdown"]

    upstream_components = ui_components["upstream_components"]

    # Connect run tests button to all checkboxes
    run_tests_btn.click(
        fn=_run_dataset_items,
        inputs=[
            project_dropdown,
            prompt_dropdown,
            dataset_dropdown,
            model_dropdown,
            provider_dropdown,
            temperature_slider,
            max_tokens_slider,
            prompt_component.text,
            cached_docs_dropdown,
        ]
        + [m.content for m in message_components]
        + [m.role for m in message_components]
        + [d.checkbox for d in dataset_item_rows]
        + [d.item_id for d in dataset_item_rows]
        + [v.key for v in variant_components]
        + [s.key for s in schema_components]
        + [s.value for s in schema_components]
        + [u.prompt_dropdown for u in upstream_components]
        + [u.output_dropdown for u in upstream_components],
        outputs=[run_dataset_msg, run_dataset_output],
        api_name=False,
    )
