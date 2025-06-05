import logging

import google.auth
import google.auth.exceptions
import google.cloud.logging
from google.auth.credentials import AnonymousCredentials
from google.cloud.logging_v2.handlers import StructuredLogHandler

# --- Context Variable ---
# Store the whole user dict or just email, adjust filter accordingly
# user_context: ContextVar[dict | None] = ContextVar("user_context", default=None)


# class ContextUserFilter(logging.Filter):
#     def filter(self, record):
#         print(">>>>", user_context.get())
#         try:
#             record.user = user_context.get() or "anonymous"
#         except LookupError:
#             record.user = "anonymous"
#         return True


# --- GCP Logger Setup ---
def attach_gcp_logger(
    version: str,
    epic: str,
    component: str,
    subcomponent: str,
):
    """
    Set up google-cloud-logging StructuredLogHandler, add user context filter,
    and attach it to the Python root logger.
    """
    try:
        google.auth.default()
        client = google.cloud.logging.Client()
    except google.auth.exceptions.DefaultCredentialsError:
        client = google.cloud.logging.Client(
            project="data-local-warehouse", credentials=AnonymousCredentials()
        )

    # Create the structured log handler
    handler = StructuredLogHandler(
        project_id=client.project,
        labels={
            "version": version,
            "epic": epic,
            "component": component,
            "subcomponent": subcomponent,
        },
    )

    # Get the root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    # root_logger.addFilter(ContextUserFilter())
    # Add the GCP handler
    # if not any(isinstance(h, StructuredLogHandler) for h in root_logger.handlers):
    #     root_logger.addHandler(handler)
    #     print("Attached Google Cloud StructuredLogHandler to root logger.")

    access_logger = logging.getLogger("uvicorn.access")
    access_logger.propagate = False  # <--- **STOP PROPAGATION**
    access_logger.setLevel(logging.WARNING)  # Set level high

    error_logger = logging.getLogger("uvicorn.error")
    error_logger.propagate = False  # Optional: Stop error propagation too if desired
    error_logger.setLevel(logging.WARNING)

    logging.getLogger("uvicorn").setLevel(logging.WARNING)
    logging.getLogger("google.auth").setLevel(logging.WARNING)
    # Adjust Gradio's level if needed
    # logging.getLogger("gradio").setLevel(logging.WARNING)


# --- Logger instance for our decorator ---
# Logs emitted here will go through the root logger's GCP handler
# logger = logging.getLogger(__name__)


# # --- Logging Decorator (Unchanged) ---
# def log_function_entry(func):
#     """
#     Decorator to log function entry with user email from contextvar.
#     """

#     @functools.wraps(func)
#     def wrapper_sync(*args, **kwargs):
#         user_info = user_context.get()
#         print("get from context", user_info)
#         user_email = user_info.get("email", "anonymous") if user_info else "anonymous"
#         func_name = f"{func.__module__}.{func.__name__}"
#         logger.info(f"Entering: {func_name} (User: {user_email})")
#         try:
#             return func(*args, **kwargs)
#         except Exception as e:
#             logger.error(
#                 f"Error in {func_name} (User: {user_email}): {e!r}", exc_info=True
#             )
#             raise

#     return wrapper_sync
