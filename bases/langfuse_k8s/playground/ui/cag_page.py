import gradio as gr
from langfuse_k8s.playground.ui.schema import CacheRow, CacheRowCell
from langfuse_k8s.settings.core import CAGSettings

cag_settings = CAGSettings()  # pyright: ignore


def create_cag_ui():
    # --- Status Dialog ---
    with gr.Column(visible=False) as status_dialog:
        status_message = gr.HTML("")  # For general/generation errors

    gr.Markdown("# 🧠 Cache Manager")
    gr.Markdown("Manage your document caches with a beautiful interface")
    # Create/Refresh Cache Section
    with gr.Row():
        with gr.Column():
            gr.Markdown("## 📄 Load/Refresh Cache")

            with gr.Group():
                with gr.Row():
                    document_dropdown = gr.Dropdown(
                        label="📁 Select Document from GCS",
                        choices=[],
                        interactive=True,
                        info="Choose a document from your GCS bucket",
                    )

                    model_dropdown = gr.Dropdown(
                        label="🏷️ Model",
                        value=cag_settings.GEMINI_MODEL,
                        choices=cag_settings.MODELS,
                        interactive=True,
                        info="Choose a model",
                    )

                with gr.Row():
                    refresh_files_btn = gr.Button(
                        "🔄 Refresh Files", variant="secondary"
                    )
                    create_cache_btn = gr.Button(
                        "⚡ Create/Refresh Cache", variant="primary"
                    )

    # Cache List Section
    with gr.Column(elem_classes="cache-items-container"):
        gr.Markdown("## 📋 Cache List")

        refresh_btn = gr.Button("🔄 Refresh Cache List", variant="secondary")

        with gr.Column(elem_classes="cache-scroll-wrapper"):
            # Header row
            with gr.Row(elem_classes="header-row", visible=True) as header_row:
                with gr.Column(scale=2, elem_classes="header-cell"):
                    gr.HTML("<strong>Cache Name</strong>")
                with gr.Column(scale=2, elem_classes="header-cell"):
                    gr.HTML("<strong>Metadata</strong>")
                with gr.Column(scale=2, elem_classes="header-cell"):
                    gr.HTML("<strong>Created & Expire Date</strong>")
                with gr.Column(scale=1, elem_classes="header-cell"):
                    gr.HTML("<strong>Action</strong>")

            # Table body
            with gr.Column(elem_classes="cache-table-body"):
                # Data rows
                cache_item_rows = []
                all_delete_buttons = []
                all_hidden_keys = []

                for i in range(cag_settings.MAX_CACHE_ROWS):
                    with gr.Row(visible=False, elem_classes="table-row") as row:
                        # Hidden field to store cache key for this row
                        cache_key_hidden = gr.Textbox(visible=False, value="")
                        all_hidden_keys.append(cache_key_hidden)

                        # Row cells
                        row_cells = []
                        for j in range(3):
                            with gr.Column(
                                scale=3, elem_classes="table-cell"
                            ) as cell_column:
                                cell = gr.HTML("")
                                row_cells.append(CacheRowCell(cell_column, cell))

                        # Delete button column
                        with gr.Column(scale=1, elem_classes="table-cell"):
                            delete_btn = gr.Button(
                                "🗑️ Delete", visible=False, variant="stop", size="sm"
                            )
                            all_delete_buttons.append(delete_btn)

                        cache_item_rows.append(
                            CacheRow(row, None, cache_key_hidden, row_cells, delete_btn)
                        )

                cache_item_row_vis = gr.State([r.row.visible for r in cache_item_rows])

        delete_status = gr.Textbox(label="Delete Status", visible=False)

    return {
        "refresh_btn": refresh_btn,
        "all_hidden_keys": all_hidden_keys,
        "cache_item_rows": cache_item_rows,
        "cache_item_row_vis": cache_item_row_vis,
        "all_delete_buttons": all_delete_buttons,
        "delete_status": delete_status,
        "document_dropdown": document_dropdown,
        "model_dropdown": model_dropdown,
        "refresh_files_btn": refresh_files_btn,
        "create_cache_btn": create_cache_btn,
        "status_dialog": status_dialog,
        "status_message": status_message,
    }
