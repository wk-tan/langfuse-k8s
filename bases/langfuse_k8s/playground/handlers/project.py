import gradio as gr
from langfuse_k8s.langfuse.client import get_langfuse_client
from langfuse_k8s.langfuse.core import list_datasets, list_prompts
from langfuse_k8s.settings.core import PromptPlaygroundSettings

settings = PromptPlaygroundSettings()  # pyright: ignore


def _on_project_change(project_name):
    project_config = settings.get_langfuse_config()[project_name]
    langfuse_client = get_langfuse_client(project_name, project_config)
    prompts = list_prompts(langfuse_client)
    datasets = list_datasets(
        project_config["host"],
        project_config["public_key"],
        project_config["secret_key"],
    )
    return (
        gr.Dropdown(choices=prompts, value=None),
        gr.Dropdown(choices=datasets, value=None),
        gr.update(value=None),
    )


def register_load_project_handler(ui_components):
    project_dropdown = ui_components["project_dropdown"]
    prompt_dropdown = ui_components["prompt_dropdown"]
    dataset_dropdown = ui_components["dataset_dropdown"]
    cached_docs_dropdown = ui_components["cached_docs_dropdown"]

    project_dropdown.change(
        fn=_on_project_change,
        inputs=project_dropdown,
        outputs=[prompt_dropdown, dataset_dropdown, cached_docs_dropdown],
        api_name=False,
    )
