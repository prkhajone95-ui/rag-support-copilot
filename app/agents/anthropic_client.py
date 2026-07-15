"""Port of src/lib/anthropic.ts."""

from anthropic import AsyncAnthropic

from app.config import settings

anthropic = AsyncAnthropic(api_key=settings.anthropic_api_key)

MODELS = {
    "reasoning": "claude-sonnet-5",
    "classifier": "claude-haiku-4-5-20251001",
}
