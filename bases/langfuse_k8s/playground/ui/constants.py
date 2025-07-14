import gradio as gr

# --- Tailwind Theme ---
tailwind_theme = gr.themes.Base(  # pyright: ignore  # gr.themes.Base() does exist https://www.gradio.app/guides/theming-guide
    primary_hue="blue",
    secondary_hue="slate",
    neutral_hue="slate",
    font=("Inter", "sans-serif"),
    font_mono=("Roboto Mono", "monospace"),
).set(
    button_primary_background_fill="#000000",
    button_primary_background_fill_hover="#212121",
    button_primary_text_color="white",
    button_primary_border_color="#212121",
    button_secondary_background_fill="white",
    button_secondary_text_color="#334155",
    button_secondary_border_color="#e2e8f0",
    button_border_width="1px",
    button_cancel_background_fill="white",
    button_cancel_text_color="#e06666",
    button_cancel_border_color="#e06666",
    button_large_padding="*spacing_md",
    button_large_radius="md",
    block_background_fill="white",
    block_border_width="1px",
    block_border_color="#e2e8f0",
    block_radius="0.375rem",
    block_shadow="sm",
    block_title_text_weight="600",
    block_label_text_size="sm",
    block_label_text_color="#475569",
    block_label_background_fill="white",
    block_label_text_weight="500",
    input_background_fill="white",
    input_background_fill_dark="#f8fafc",
    input_border_color="#cbd5e1",
    input_border_width="1px",
    input_radius="0.375rem",
    input_shadow="sm",
    input_padding="md",
    body_text_color="#334155",
    body_text_size="0.875rem",
    body_text_weight="400",
    layout_gap="1rem",
    panel_background_fill="#ffffff",
    panel_border_color="#e2e8f0",
    container_radius="0.375rem",
)

sticky_css = """
.delete-btn {
    color: #ef4444;
}

.delete-btn:hover {
    color: #b91c1c;
}

.variant-key {
    border: none !important;
    background-color: #f3f4f6 !important;
    padding: 0 !important;
    box-shadow: none !important;
    width: 100px !important;
    margin: 0 !important;
    word-wrap: break-word !important;
    white-space: normal !important;
    overflow-wrap: break-word !important;
}

/* Target the hidden div inside variant-key */
.variant-key > div {
    padding: 0 !important;
    margin: 0 !important;
    word-wrap: break-word !important;
    white-space: normal !important;
    overflow-wrap: break-word !important;
}

.settings-panel {
    background-color: #f3f4f6;
    border-radius: 8px;
    padding: 1rem;
}

.dataset-items-container {
    overflow-x: auto;
    max-width: 100%;
}

/* Inner wrapper holds both header and table */
.dataset-scroll-wrapper {
    width: max-content;  /* Auto-size to fit content */
    min-width: 100%;     /* At least full width */
}

/* Header row styles */
.header-row {
    background-color: #f3f4f6;
    padding: 12px 16px;
    border-bottom: 1px solid #ddd;
    z-index: 1;
}

/* Table body scrolls vertically */
.dataset-table-body {
    max-height: 400px;
    overflow-y: auto;
    padding-right: 8px;
}

.header-cell .gr-html,
.table-cell .gr-html {
    min-width: 10px;         /* Minimum width per cell */
    max-width: 50px;        /* 🔧 Reduce this to make cells thinner */
    white-space: normal;
    word-break: break-word;
    overflow-wrap: break-word;
}

.gray-title .gr-accordion-button {
    color: #6b7280; /* Tailwind's gray-500 */
    font-weight: 500;
}

.document-cache-row {
    gap: 8px !important;
    align-items: flex-end !important;
}

.document-cache-row {
    display: grid !important;
    grid-template-columns: 1fr 40px !important;
    gap: 8px !important;
    align-items: flex-end !important;
}

/* Make dropdown fill its grid cell */
.cached-docs-dropdown {
    width: 100% !important;
}

/* Style the refresh button */
.refresh-button-container button {
    min-width: 36px !important;
    width: 36px !important;
    padding: 4px !important;
    border-radius: 4px !important;
    height: 36px !important;
    display: flex !important;
    justify-content: center !important;
    align-items: center !important;
}

.gray-button {
    background-color: #6b7280 !important;
    color: white !important;
}
.gray-button:hover {
    background-color: #9ca3af !important;
}
"""

ERROR_HTML_TEMPLATE = '<div style="background-color: #fee2e2; border: 1px solid #ef4444; color: #b91c1c; padding: 0.75rem; border-radius: 0.375rem; font-weight: 500; margin: 0.5rem 0;">⚠️ {error_message}.</div>'
SUCCESS_HTML_TEMPLATE = '<div style="background-color: #dcfce7; border: 1px solid #22c55e; color: #166534; padding: 0.75rem; border-radius: 0.375rem; font-weight: 500; margin: 0.5rem 0;">✅ {success_message}</div>'
INFO_HTML_TEMPLATE = '<div style="background-color: #f3f4f6; border: 1px solid #d1d5db; color: #374151; padding: 0.75rem; border-radius: 0.375rem; font-weight: 500; margin: 0.5rem 0;">ℹ️ {info_message}</div>'
