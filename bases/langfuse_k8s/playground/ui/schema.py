from dataclasses import dataclass

import gradio as gr


@dataclass
class CacheRowCell:
    column: gr.Column
    cell: gr.HTML


@dataclass
class CacheRow:
    row: gr.Row
    checkbox: bool | None
    cache_key_hidden: gr.Textbox
    row_cells: list[CacheRowCell]
    delete_btn: gr.Button


@dataclass
class TextPrompt:
    row: gr.Row
    text: gr.TextArea


@dataclass
class ChatPrompt:
    row: gr.Row
    role: gr.Dropdown
    content: gr.Textbox
    labels: gr.HTML
    up_btn: gr.Button
    down_btn: gr.Button
    delete_btn: gr.Button


@dataclass
class SchemaRow:
    row: gr.Row
    key: gr.Textbox
    value: gr.Textbox
    delete_btn: gr.Button


@dataclass
class VariantRow:
    row: gr.Row
    key: gr.HTML
    value: gr.Textbox


@dataclass
class DatasetRowCell:
    cell_column: gr.Column
    cell: gr.HTML


@dataclass
class DatasetRow:
    row: gr.Row
    checkbox: gr.Checkbox
    item_id: gr.HTML
    row_cells: list[DatasetRowCell]


@dataclass
class UpstreamPromptRow:
    row: gr.Row
    prompt_dropdown: gr.Dropdown
    output_dropdown: gr.Dropdown
    variable_name: gr.HTML
    delete_btn: gr.Button
