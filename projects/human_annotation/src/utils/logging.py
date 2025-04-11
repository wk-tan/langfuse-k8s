import google.auth
import google.auth.exceptions
import google.cloud.logging
from google.auth.credentials import AnonymousCredentials
from google.cloud.logging_v2.handlers import StructuredLogHandler, setup_logging


def attach_gcp_logger(
    version: str, epic: str, component: str, subcomponent: str, **kwargs
):
    """Set up a google-cloud-logging handler and attach it to the Python root logger.

    Args:
        version (str): Semantic release version.
        epic (str): Jira epic.
        component (str): Jira component.
        subcomponent (str): The subfolder name within the workspace or service name.
    """
    try:
        google.auth.default()
        client = google.cloud.logging.Client()
    except google.auth.exceptions.DefaultCredentialsError:
        client = google.cloud.logging.Client(
            project="data-local-warehouse", credentials=AnonymousCredentials()
        )

    handler = StructuredLogHandler(
        project_id=client.project,
        labels={
            "version": version,
            "epic": epic,
            "component": component,
            "subcomponent": subcomponent,
        },
    )
    setup_logging(handler)
