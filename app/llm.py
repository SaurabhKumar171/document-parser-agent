import os
import time
import random
from dotenv import load_dotenv
from google import genai

load_dotenv()

MAX_ATTEMPTS = 3

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


def is_retryable_error(error: Exception) -> bool:
    """Check whether an API error is likely temporary."""

    status_code = getattr(error, "status_code", None)

    if status_code is None:
        status_code = getattr(error, "code", None)

    try:
        if int(status_code) in RETRYABLE_STATUS_CODES:
            return True
    except (TypeError, ValueError):
        pass

    message = str(error).lower()

    temporary_error_messages = [
        "high demand",
        "temporarily unavailable",
        "try again later",
        "service unavailable",
    ]

    return any(text in message for text in temporary_error_messages)

def test_retry_logic():
    attempts = 0

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            attempts += 1
            print(f"Attempt: {attempt}")

            # Simulate Gemini failing twice
            if attempts <= 2:
                raise Exception(
                    "503 Service unavailable: high demand"
                )

            print("Request succeeded!")
            return "Success"

        except Exception as error:
            if not is_retryable_error(error) or attempt == MAX_ATTEMPTS:
                raise

            delay = (2 ** (attempt - 1)) + random.uniform(0, 0.3)

            print(f"Retrying in {delay:.2f} seconds...")
            time.sleep(delay)

    raise RuntimeError("All attempts failed")

def generate_answer(document_text: str, instruction: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("Gemini API key is not configured")

    client = genai.Client(api_key=api_key)

    prompt = f"""
        You are a document analysis assistant.

        Follow the user's instruction using only the provided document.
        If requested information is missing, say it is not available in the document.

        DOCUMENT:
        {document_text}

        USER INSTRUCTION:
        {instruction}
    """

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = client.interactions.create(
                model="gemini-3.5-flash-lite",
                input=prompt
            )

            return response.output_text or ""

        except Exception as error:
            if not is_retryable_error(error) or attempt == MAX_ATTEMPTS:
                raise

            delay = (2 ** (attempt - 1)) + random.uniform(0, 0.3)

            print(
                f"Gemini request failed. "
                f"Retrying attempt {attempt + 1}/{MAX_ATTEMPTS} "
                f"in {delay:.2f} seconds."
            )

            time.sleep(delay)

    raise RuntimeError("Gemini request failed after all retry attempts")


if __name__ == "__main__":
    result = test_retry_logic()
    print("Final result:", result)