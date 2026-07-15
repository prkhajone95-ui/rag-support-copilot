from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./dev.db"

    anthropic_api_key: str = ""
    voyage_api_key: str = ""

    nextauth_secret: str = "change-me"
    nextauth_url: str = "http://localhost:8501"

    slack_webhook_url: str = ""

    human_avg_resolution_seconds: float = 660
    assumed_agent_hourly_cost: float = 25


settings = Settings()

# --- Constants (port of src/lib/constants.ts) ---
TOP_K = 5
RETRIEVAL_MIN_SCORE = 0.75
LLM_MIN_CONFIDENCE = 0.6
FRUSTRATION_ESCALATE = 0.65
FRUSTRATION_ESCALATE_WITH_NEGATIVE_SENTIMENT = 0.5

CHUNK_SIZE = 800
CHUNK_OVERLAP = 150

REACT_MAX_ITERATIONS = 5
