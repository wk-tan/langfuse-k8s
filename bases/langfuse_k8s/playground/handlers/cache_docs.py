import gradio as gr
from langfuse_k8s.playground.helper.cag import cache_manager
from langfuse_k8s.playground.ui.constants import (
    ERROR_HTML_TEMPLATE,
    INFO_HTML_TEMPLATE,
    SUCCESS_HTML_TEMPLATE,
)
from langfuse_k8s.settings.core import CAGSettings

cag_settings = CAGSettings()  # pyright: ignore


def get_cache_list_updates():
    """Get cache list and prepare UI updates."""
    caches = cache_manager.get_cache_list()

    # Prepare visibility updates for rows
    row_visibility = [False] * cag_settings.MAX_CACHE_ROWS

    # Prepare cell updates
    all_cell_updates = []
    all_delete_btn_updates = []
    all_hidden_key_updates = []

    for i in range(cag_settings.MAX_CACHE_ROWS):
        if i < len(caches):
            cache = caches[i]
            row_visibility[i] = True

            # Update cells: Name, Document, Cache Key
            all_cell_updates.extend(
                [
                    gr.update(
                        value=f"<strong>Key:</strong> {cache['key'].split('/')[-1]}"
                    ),
                    gr.update(
                        value=f"""
                    <div style='font-size: 0.95em;'>
                        <div><strong>Document:</strong> {cache["metadata"]["document"]}</div>
                        <div><strong>Model:</strong> <code>{cache["metadata"]["model"].split("/")[-1]}</code></div>
                    </div>
                """
                    ),
                    gr.update(
                        value=f"""
                    <div style='font-size: 0.95em; color: #444;'>
                        <div><strong>Created:</strong> <code>{cache["datetime"]["created_at"].isoformat()}</code></div>
                        <div><strong>Expires:</strong> <code>{cache["datetime"]["expire_at"].isoformat()}</code></div>
                    </div>
                """
                    ),
                ]
            )

            # Update delete button and hidden key
            all_delete_btn_updates.append(gr.update(visible=True))
            all_hidden_key_updates.append(gr.update(value=cache["key"]))
        else:
            # Empty row
            all_cell_updates.extend(
                [gr.update(value=""), gr.update(value=""), gr.update(value="")]
            )
            all_delete_btn_updates.append(gr.update(visible=False))
            all_hidden_key_updates.append(gr.update(value=""))

    return (
        row_visibility,
        all_cell_updates,
        all_delete_btn_updates,
        all_hidden_key_updates,
    )


# Event handlers
def refresh_cache_list():
    row_vis, cell_updates, btn_updates, key_updates = get_cache_list_updates()
    return [row_vis] + cell_updates + btn_updates + key_updates


def refresh_files():
    return gr.update(choices=cache_manager.storage_client.list_gcs_files())


def create_cache_handler(document_name, model_name):
    """Create or refresh cache from GCS document."""
    if not document_name:
        return (
            INFO_HTML_TEMPLATE.format(info_message="Please select a document"),
            gr.update(visible=True),
            *([gr.update()] * (cag_settings.MAX_CACHE_ROWS * 4)),
        )

    result = cache_manager.create_cache(document_name, model_name)
    row_vis, cell_updates, btn_updates, key_updates = get_cache_list_updates()

    return (
        [
            SUCCESS_HTML_TEMPLATE.format(success_message=result),
            gr.update(visible=True),
            row_vis,
        ]
        + cell_updates
        + btn_updates
        + key_updates
    )


def delete_cache_handler(row_index, *all_hidden_keys):
    cache_key = all_hidden_keys[row_index]
    if cache_key:
        result = cache_manager.delete_cache(cache_key)
        row_vis, cell_updates, btn_updates, key_updates = get_cache_list_updates()

        return (
            [
                SUCCESS_HTML_TEMPLATE.format(success_message=result),
                gr.update(visible=False),
                row_vis,
            ]
            + cell_updates
            + btn_updates
            + key_updates
        )

    return [
        ERROR_HTML_TEMPLATE.format(error_message="No cache key found"),
        gr.update(visible=True),
        gr.update(),
    ] + [gr.update()] * (cag_settings.MAX_CACHE_ROWS * 4)


def register_cag_handler(ui_components):
    refresh_btn = ui_components["refresh_btn"]
    all_hidden_keys = ui_components["all_hidden_keys"]
    all_delete_buttons = ui_components["all_delete_buttons"]
    cache_item_rows = ui_components["cache_item_rows"]
    cache_item_row_vis = ui_components["cache_item_row_vis"]
    delete_status = ui_components["delete_status"]
    document_dropdown = ui_components["document_dropdown"]
    model_dropdown = ui_components["model_dropdown"]
    refresh_files_btn = ui_components["refresh_files_btn"]
    create_cache_btn = ui_components["create_cache_btn"]
    status_dialog = ui_components["status_dialog"]
    status_message = ui_components["status_message"]

    # Wire up events
    all_cache_outputs = (
        [cache_item_row_vis]
        + [cell.cell for row in cache_item_rows for cell in row.row_cells]
        + all_delete_buttons
        + all_hidden_keys
    )

    refresh_btn.click(refresh_cache_list, outputs=all_cache_outputs, api_name=False)

    refresh_files_btn.click(refresh_files, outputs=document_dropdown, api_name=False)

    create_cache_btn.click(
        create_cache_handler,
        inputs=[document_dropdown, model_dropdown],
        outputs=[status_message, status_dialog] + all_cache_outputs,
        api_name=False,
    )

    # # Wire up delete buttons
    for i, delete_btn in enumerate(all_delete_buttons):
        delete_btn.click(
            lambda *keys, index=i: delete_cache_handler(index, *keys),
            inputs=all_hidden_keys,
            outputs=[delete_status, status_dialog] + all_cache_outputs,
            api_name=False,
        )

    # Update row visibility based on state
    def update_row_visibility(vis_state):
        updates = []
        for i, row in enumerate(cache_item_rows):
            updates.append(gr.update(visible=vis_state[i]))
        return updates

    cache_item_row_vis.change(
        update_row_visibility,
        inputs=cache_item_row_vis,
        outputs=[row.row for row in cache_item_rows],
        api_name=False,
    )
