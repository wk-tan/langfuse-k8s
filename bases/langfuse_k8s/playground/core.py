import gradio as gr
import uvicorn
from fastapi import FastAPI
from langfuse_k8s.gcp.logging.core import attach_gcp_logger
from langfuse_k8s.playground.handlers.cache import register_cag_handler
from langfuse_k8s.playground.handlers.dataset import (
    register_load_dataset_handler,
    register_run_dataset_handler,
)
from langfuse_k8s.playground.handlers.project import register_load_project_handler
from langfuse_k8s.playground.handlers.prompt import (
    register_load_prompt_handler,
    register_run_prompt_handler,
)
from langfuse_k8s.playground.handlers.ui_callbacks import register_prompt_ui_callbacks
from langfuse_k8s.playground.helper import auth
from langfuse_k8s.playground.ui.constants import sticky_css, tailwind_theme
from langfuse_k8s.playground.ui.layout import create_main_ui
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
    ui_components = create_main_ui()

    register_prompt_ui_callbacks(ui_components)

    register_load_project_handler(ui_components)
    register_load_prompt_handler(ui_components)
    register_run_prompt_handler(ui_components)
    register_load_dataset_handler(ui_components)
    register_run_dataset_handler(ui_components)
    register_cag_handler(ui_components)

app = gr.mount_gradio_app(
    app, playground_app, path="/playground", auth_dependency=auth.get_user
)


if __name__ == "__main__":
    uvicorn.run(
        app,
        access_log=False,
    )
