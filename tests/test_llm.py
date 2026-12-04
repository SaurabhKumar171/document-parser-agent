
from unittest.mock import MagicMock
from types import SimpleNamespace

import pytest

from app.llm import generate_answer


@pytest.fixture
def mock_gemini(monkeypatch):
    # Prevent tests from using a real API key or Gemini API.
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")

    client = MagicMock()

    # Replace the real Gemini client with our mock.
    monkeypatch.setattr(
        "app.llm.genai.Client",
        lambda api_key: client
    )

    # Avoid waiting during retry tests.
    monkeypatch.setattr("app.llm.time.sleep", lambda seconds: None)

    return client


def test_success_on_first_attempt(mock_gemini):
    mock_gemini.interactions.create.return_value = (
        SimpleNamespace(output_text="Document summary")
    )

    result = generate_answer("Sample document", "Summarize it")

    assert result == "Document summary"
    assert mock_gemini.interactions.create.call_count == 1


def test_success_after_retries(mock_gemini):
    mock_gemini.interactions.create.side_effect = [
        Exception("503 high demand"),
        Exception("503 high demand"),
        SimpleNamespace(output_text="Success after retries")
    ]

    result = generate_answer("Sample document", "Summarize it")

    assert result == "Success after retries"
    assert mock_gemini.interactions.create.call_count == 3


def test_non_retryable_error(mock_gemini):
    mock_gemini.interactions.create.side_effect = (
        Exception("Invalid API key")
    )

    with pytest.raises(Exception, match="Invalid API key"):
        generate_answer("Sample document", "Summarize it")

    assert mock_gemini.interactions.create.call_count == 1


def test_failure_after_all_attempts(mock_gemini):
    mock_gemini.interactions.create.side_effect = [
        Exception("503 high demand"),
        Exception("503 high demand"),
        Exception("503 high demand")
    ]

    with pytest.raises(Exception, match="high demand"):
        generate_answer("Sample document", "Summarize it")

    assert mock_gemini.interactions.create.call_count == 3
