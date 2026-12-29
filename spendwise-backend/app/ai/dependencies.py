from fastapi import Request
from google import genai


def get_ai_client(request: Request) -> genai.Client:
    return request.app.state.ai_client