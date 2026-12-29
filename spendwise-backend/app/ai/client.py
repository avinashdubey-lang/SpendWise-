from google import genai

from app.core.config import Settings


def create_ai_client(settings: Settings) -> genai.Client:
    return genai.Client(
        api_key=settings.gemini_api_key.get_secret_value(),
    )