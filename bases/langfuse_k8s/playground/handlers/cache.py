import gradio as gr
from langfuse_k8s.playground.helper.cag import cache_manager
from langfuse_k8s.playground.ui.constants import ERROR_HTML_TEMPLATE
from langfuse_k8s.settings.core import CAGSettings, PromptPlaygroundSettings

settings = PromptPlaygroundSettings()  # pyright: ignore
cag_settings = CAGSettings()  # pyright: ignore


def _load_docs():
    """
    List documents in GCS
    """
    files = cache_manager.storage_client.list_gcs_files(prefix="DE")
    print(files)
    return gr.Dropdown(choices=files + [""], value=None)


def _load_cache(cached_docs_dropdown, model_dropdown):
    print(cached_docs_dropdown)
    print(model_dropdown)
    cag_error_update = gr.update(value="")
    cag_error_vis = gr.update(visible=False)

    key = (model_dropdown, cached_docs_dropdown)

    try:
        if cached_docs_dropdown == "" or cached_docs_dropdown is None:
            pass

        elif model_dropdown not in cag_settings.MODELS:
            raise Exception(f"Models have to be {cag_settings.MODELS}")

        else:
            cache_name = cache_manager.get_cache_name(key)

            if not cache_name:
                combined_markdown = cache_manager._load_data([cached_docs_dropdown])
                cache_manager.create_cache(key, combined_markdown)
    except Exception as e:
        cag_error_update = gr.update(value=ERROR_HTML_TEMPLATE.format(error_message=e))
        cag_error_vis = gr.update(visible=True)

    return cag_error_update, cag_error_vis


def register_cag_handler(ui_components):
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

    cache_refresh_btn.click(
        fn=_load_docs,
        inputs=[],
        outputs=cached_docs_dropdown,
    )
    cached_docs_dropdown.change(
        fn=_load_cache,
        inputs=[cached_docs_dropdown, model_dropdown],
        outputs=[error_message, error_dialog],
    )
