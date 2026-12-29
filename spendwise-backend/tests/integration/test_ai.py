import pytest
import httpx

from types import SimpleNamespace
from google.genai.errors import ServerError, ClientError


@pytest.mark.integration
def test_ai_chat_success(
    client, auth_headers,
    ai_chat_payload, mock_gemini
):
    expected_response = "Reduce unnecessary expenses."

    mock_gemini.return_value = SimpleNamespace(
        text=expected_response
    )

    response = client.post(
        "/ai/chat",
        json=ai_chat_payload,
        headers=auth_headers
    )

    assert response.status_code == 200

    assert response.json()["response"] == expected_response

    mock_gemini.assert_called_once()

@pytest.mark.integration
def test_ai_request_construction(
    client, auth_headers,
    ai_chat_payload, mock_gemini
):
    from app.core.config import get_settings

    settings = get_settings()
    from app.ai.prompts import SPENDWISE_SYSTEM_PROMPT

    mock_gemini.return_value = SimpleNamespace(
        text="Test AI response"
    )

    response = client.post(
        "/ai/chat",
        json=ai_chat_payload,
        headers=auth_headers
    )

    assert response.status_code == 200

    mock_gemini.assert_called_once()

    kwargs = mock_gemini.call_args.kwargs

    assert kwargs["model"] == settings.gemini_model

    assert ai_chat_payload["question"] in kwargs["contents"]

    assert (
        kwargs["config"].system_instruction
        == SPENDWISE_SYSTEM_PROMPT
    )

@pytest.mark.integration
@pytest.mark.parametrize(
    "exception, expected_status, expected_detail",
    [
        (
            ServerError(
                503,
                {"error": {"message": "Service unavailable"}}
            ),
            503,
            "AI service is temporarily unavailable. Please try again later."
        ),
        (
            ClientError(
                400,
                {"error": {"message": "Invalid request"}}
            ),
            502,
            "Unable to process the AI request."
        ),
        (
            TimeoutError("Timeout"),
            504,
            "AI service request timed out.",
        ),
        (
            httpx.ReadTimeout("Provider timed out"),
            504,
            "AI service request timed out.",
        ),
        (
            httpx.ConnectError("Provider connection failed"),
            503,
            "AI service is temporarily unavailable. Please try again later.",
        ),
    ]
)
def test_ai_provider_failure(
    client, auth_headers,
    ai_chat_payload, mock_gemini,
    exception, expected_status, expected_detail
):
    mock_gemini.side_effect = exception

    response = client.post(
        "/ai/chat",
        json=ai_chat_payload,
        headers=auth_headers
    )

    assert response.status_code == expected_status

    assert response.json()["detail"] == expected_detail

    mock_gemini.assert_called_once()

@pytest.mark.integration
def test_ai_missing_finance(
    client, auth_headers,
    finance_payload, mock_gemini
):
    response = client.post(
        "/ai/chat",
        json={
            "month": finance_payload["month"],
            "year": finance_payload["year"],
            "question": "Analyze my spending"
        },
        headers=auth_headers
    )

    assert response.status_code == 404

    assert response.json()["detail"] == (
        "Monthly finance not found"
    )

    mock_gemini.assert_not_called()

@pytest.mark.integration
@pytest.mark.parametrize(
    "question",
    ["", "a" * 1001]
)
def test_ai_invalid_question(
    client, auth_headers,
    finance_payload, mock_gemini, question
):
    response = client.post(
        "/ai/chat",
        json={
            "month": finance_payload["month"],
            "year": finance_payload["year"],
            "question": question
        },
        headers=auth_headers
    )

    assert response.status_code == 422

    mock_gemini.assert_not_called()