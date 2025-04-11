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
    GCP_REGION_SUFFIX: str
    # JIRA
    EPIC: str
    COMPONENT: str
    # AUTH
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str

    # @computed_field  # Ensures it is always derived from GCP_REGION_SUFFIX
    @property
    def DATASET(self) -> str:
        return f"llm_experiment{self.GCP_REGION_SUFFIX}"
