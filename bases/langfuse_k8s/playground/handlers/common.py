import json
import re
from itertools import islice

import gradio as gr
from langfuse_k8s.gcp.vertexai.core import run_vertexai_llm
from langfuse_k8s.langfuse.core import wrap_langfuse_llm_run
from langfuse_k8s.settings.core import PromptPlaygroundSettings

settings = PromptPlaygroundSettings()  # pyright: ignore


def run_llm_wrapper(
    langfuse_client, prompt, variants, session_info, trace_id=None, cached_content=None
) -> str:
    print("use_cag", cached_content)
    if prompt.config["provider"] == "Google":
        run_llm = run_vertexai_llm(cached_content)
        llm_response = wrap_langfuse_llm_run(
            run_llm, langfuse_client, prompt, variants, session_info, trace_id
        )

    else:
        llm_response = f"Run LLM on {prompt} and {variants} on session {session_info}."

        if prompt.config.get("schemas"):
            llm_response = """
        ```json
        {"some_schema_lor": "{llm_response}"}
        ```
        """

    return llm_response


def reorder_header_keys(header_keys, priority_keys=["employee_name", "company_name"]):
    priority = [key for key in priority_keys if key in header_keys]
    remaining_keys = sorted([key for key in header_keys if key not in priority_keys])
    return priority + remaining_keys


def format_variable_list(vars, num_cols=5):
    # Split into rows with num_cols items
    rows = [vars[i : i + num_cols] for i in range(0, len(vars), num_cols)]

    # Convert to HTML table
    html = "<table>"
    for row in rows:
        html += "<tr>"
        for col in row:
            html += (
                f"<td style='padding-right: 24px; white-space: nowrap;'>• {col}</td>"
            )
        html += "</tr>"
    html += "</table>"
    return html


def unpack_list_by_sizes(data, sizes: list[int]):
    """
    Unpacks a list into sub-lists based on a list of sizes.

    Args:
        data: The input list or tuple.
        sizes: A list of integers representing the size of each chunk.

    Returns:
        A list containing the unpacked sub-lists.
    """
    data_iter = iter(data)
    unpacked = [list(islice(data_iter, size)) for size in sizes]

    # Optional check for leftovers
    try:
        next(data_iter)
        print("Warning: Extra arguments detected in unpack_list_by_sizes.")
    except StopIteration:
        pass
    return unpacked


def extract_json_from_markdown(text: str) -> dict:
    """
    Extracts a JSON object embedded within a Markdown code block.

    Searches for a ```json ... ``` block in the input text and parses the
    content within it as JSON.

    Args:
        text: The input string containing the Markdown with embedded JSON.

    Returns:
        A dictionary representing the parsed JSON object.

    Raises:
        ValueError: If no valid JSON block is found in the text.
    """
    match = re.search(r"```json\s*(\{.*?\})\s*```", text, re.DOTALL)
    if not match:
        raise ValueError("No valid JSON block found.")
    json_text = match.group(1)
    return json.loads(json_text)


def generate_pretty_markdown(data: dict) -> str:
    """
    Formats a dictionary into a simple, human-readable Markdown string.

    Each key-value pair is represented with the key as a bold header
    followed by the value on the next line.

    Args:
        data: The dictionary to format.

    Returns:
        A string formatted in Markdown.
    """
    lines = []
    for key, value in data.items():
        lines.append(f"**{key}**\n")
        lines.append(f"{value}\n")
    return "\n".join(lines)


def reformat_to_pretty_markdown(text: str) -> str:
    """
    Extracts JSON from Markdown and reformats it into pretty Markdown.

    Combines `extract_json_from_markdown` and `generate_pretty_markdown`.

    Args:
        text: The input string containing Markdown with embedded JSON.

    Returns:
        A string containing the reformatted data in Markdown.

    Raises:
        ValueError: If no valid JSON block is found in the text.
    """
    data = extract_json_from_markdown(text)
    return generate_pretty_markdown(data)


def update_variants_from_all_messages(
    all_contents,
    variant_keys,
    variant_values,
    variant_visibilities,
):
    """
    Updates Gradio UI variant components based on variables found in messages.

    Scans through all provided message contents to find template variables
    (e.g., {{variable_name}}). It updates the provided lists of Gradio
    variant keys, values, and visibility flags based on the discovered
    variables, preserving existing values where possible and adding new
    variables found.

    Args:
        all_contents: An iterable of strings (message contents) to scan for variables.
        variant_keys: A list of current variant keys (strings).
        variant_values: A list of current variant values corresponding to the keys.
        variant_visibilities: A list of booleans indicating the visibility of each variant row.

    Returns:
        A list containing Gradio update objects for keys, values, and the updated
        visibility list. The format is [*key_updates, *value_updates, visibility_list].
    """
    all_vars_found = set()
    for content in all_contents:
        if content:
            found = re.findall(r"\{\{(.*?)\}\}", str(content))
            all_vars_found.update(
                f.strip() for f in found if f.strip() and " " not in f.strip()
            )

    existing_variants = {key: i for i, key in enumerate(variant_keys) if key}

    overlap_variant_keys = set(existing_variants.keys()) & all_vars_found
    new_variant_keys = all_vars_found - overlap_variant_keys
    final_variant_keys = list(overlap_variant_keys.union(new_variant_keys))

    update_keys = [gr.update(value="") for _ in range(settings.MAX_VARIANT_ROWS)]
    update_values = [gr.update(value="") for _ in range(settings.MAX_VARIANT_ROWS)]

    for idx in range(settings.MAX_VARIANT_ROWS):
        if idx < len(final_variant_keys):
            old_index = existing_variants.get(final_variant_keys[idx])
            if old_index is not None:
                update_values[idx] = gr.update(value=variant_values[old_index])
            else:
                update_values[idx] = gr.update(value="")
            update_keys[idx] = gr.update(value=final_variant_keys[idx])
            variant_visibilities[idx] = True
        else:
            variant_visibilities[idx] = False

    return update_keys, update_values, variant_visibilities


def format_upstream_prompt_var_name(prompt_name):
    return f"upstream_{prompt_name.replace('-', '_')}"


def disable_variant_keys_if_upstream(upstream_prompt_name, *args):
    variant_keys, variant_values = unpack_list_by_sizes(
        args,
        sizes=[
            settings.MAX_VARIANT_ROWS,
            settings.MAX_VARIANT_ROWS,
        ],
    )

    update_var_values = variant_values
    if upstream_prompt_name:
        for i, (k, v) in enumerate(zip(variant_keys, variant_values)):
            if k == format_upstream_prompt_var_name(upstream_prompt_name):
                update_var_values[i] = gr.update(
                    value="", placeholder="Set by upstream prompt", interactive=False
                )
            else:
                update_var_values[i] = gr.update(
                    value=v, placeholder="Value", interactive=True
                )

    else:
        update_var_values = [
            gr.update(placeholder="Value", interactive=True)
        ] * settings.MAX_VARIANT_ROWS

    return update_var_values
