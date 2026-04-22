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
    MAX_DATASET_ITEM_CHAR: int = 500
    GOOGLE_MODELS: list[str] = [
        "gemini-3.1-pro-preview",
        "gemini-3.1-flash-lite-preview",
        "gemini-3-flash-preview",
        "gemini-2.5-pro",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
    ]
    ANTHROPIC_MODELS: list[str] = [
        "anthropic/claude-opus-4-7",
        "anthropic/claude-opus-4-5",
        "anthropic/claude-sonnet-4-6",
        "anthropic/claude-sonnet-4-5",
    ]

    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    SECRET_KEY: str
    OPENAI_API_KEY: str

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
    GEMINI_MODEL: str = "gemini-2.5-pro"
    BUCKET_NAME: str = "data_grounding_test"
    MODELS: list[str] = [
        "gemini-2.5-pro",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
    ]
    TTL: int = 60 * 60 * 12
