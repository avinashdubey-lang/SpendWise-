from app.core.config import get_settings
from google import genai


settings = get_settings()

client = genai.Client(
    api_key=settings.gemini_api_key.get_secret_value(),
)