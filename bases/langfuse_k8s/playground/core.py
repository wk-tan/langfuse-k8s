import gradio as gr
import uvicorn
from fastapi import FastAPI
from langfuse_k8s.gcp.logging.core import attach_gcp_logger
from langfuse_k8s.playground.handlers.cache_docs import register_cag_handler
from langfuse_k8s.playground.handlers.dataset import (
    register_load_dataset_handler,
    register_run_dataset_handler,
)
from langfuse_k8s.playground.handlers.project import register_load_project_handler
from langfuse_k8s.playground.handlers.prompt import (
    register_load_prompt_handler,
    register_run_prompt_handler,
    register_upstream_prompt_handler,
)
from langfuse_k8s.playground.handlers.ui_callbacks import register_prompt_ui_callbacks
from langfuse_k8s.playground.helper import auth
from langfuse_k8s.playground.ui.cag_page import create_cag_ui
from langfuse_k8s.playground.ui.constants import sticky_css, tailwind_theme
from langfuse_k8s.playground.ui.playground_page import create_playground_ui
from langfuse_k8s.settings.core import PromptPlaygroundSettings
from starlette.middleware.sessions import SessionMiddleware

settings = PromptPlaygroundSettings()  # pyright: ignore
attach_gcp_logger(
    version=settings.VERSION,
    epic=settings.EPIC,
    component=settings.COMPONENT,
    subcomponent="ui",
)


app = FastAPI()

app.include_router(auth.router, tags=["auth"])
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)


with gr.Blocks(theme=tailwind_theme, css=sticky_css) as playground_app:
    ui_components = create_playground_ui()

    register_prompt_ui_callbacks(ui_components)

    register_load_project_handler(ui_components)
    register_load_prompt_handler(ui_components)
    register_upstream_prompt_handler(ui_components)
    register_run_prompt_handler(ui_components)
    register_load_dataset_handler(ui_components)
    register_run_dataset_handler(ui_components)

app = gr.mount_gradio_app(
    app, playground_app, path="/playground", auth_dependency=auth.get_user
)


with gr.Blocks(
    title="Cache Manager",
    css="""
    .cache-container { margin: 20px 0; }
    .cache-header { font-size: 1.2em; font-weight: bold; margin-bottom: 15px; }
    .create-section { background: #f8f9fa; padding: 20px; border-radius: 8px; margin: 20px 0; }
    .status-success { color: #28a745; font-weight: bold; }
    .status-error { color: #dc3545; font-weight: bold; }
""",
) as cag_app:
    ui_components = create_cag_ui()

    register_cag_handler(ui_components)

app = gr.mount_gradio_app(app, cag_app, path="/cag", auth_dependency=auth.get_user)

if __name__ == "__main__":
    uvicorn.run(
        app,
        access_log=False,
    )
