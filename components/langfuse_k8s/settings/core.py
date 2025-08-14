from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(case_sensitive=True, env_file=".env")  # pyright: ignore
    # Project
    ENVIRONMENT: str
    VERSION: str
    # GCP
    GCP_PROJECT_ID: str
    GCP_REGION: str
    # GCP_REGION_ABBREV: str
    # GCP_REGION_SUFFIX: str
    # JIRA
    EPIC: str
    COMPONENT: str


class APIKeys(BaseSettings):
    public_key: str
    secret_key: str


class PromptPlaygroundSettings(Settings):  # to change to Settings
    MAX_MESSAGE_ROWS: int = 15
    INITIAL_MESSAGE_ROWS: int = 2
    MAX_SCHEMA_ROWS: int = 10
    INITIAL_SCHEMA_ROWS: int = 1
    MAX_VARIANT_ROWS: int = 20
    MAX_DATASET_COLUMNS: int = 50
    MAX_DATASET_ROWS: int = 30
    MAX_DATASET_ITEM_CHAR: int = 500
    MAX_UPSTREAM_PROMPTS: int = 5

    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    SECRET_KEY: str

    LANGFUSE_HOST: str = "https://sandbox-langfuse.pulsifi.dev"
    LANGFUSE_API_KEYS: dict[str, APIKeys]

    def get_langfuse_config(self) -> dict[str, dict[str, str]]:
        """
        Returns a dictionary of project configurations for Langfuse in the format:
        {
            "project_name_a": {"secret_keysk": "secret_key_a", "secret_key": "public_key_a", "host": "host_url"},
            "project_name_b": {"secret_key": "secret_key_b", "secret_key": "public_key_b", "host": "host_url"}
        }
        """
        config = {}

        for project_name, keys in self.LANGFUSE_API_KEYS.items():
            config[project_name] = {
                "secret_key": keys.secret_key,
                "public_key": keys.public_key,
                "host": self.LANGFUSE_HOST,
            }

        return config


class CAGSettings(Settings):
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    SECRET_KEY: str

    MAX_CACHE_ROWS: int = 20
    GEMINI_MODEL: str = "gemini-2.5-pro-preview-05-06"
    BUCKET_NAME: str = "data_grounding_test"
    MODELS: list[str] = [
        "gemini-2.5-pro-preview-05-06",
        "gemini-2.5-flash-preview-05-20",
        "gemini-2.0-flash-001",
        "gemini-2.0-flash-lite",
    ]
    TTL: int = 60 * 60 * 12
