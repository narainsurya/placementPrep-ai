from collections.abc import Iterator
import time
from typing import TypeVar

from fastapi import HTTPException, status
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from app.core.config import Settings

T = TypeVar("T", bound=BaseModel)

FALLBACK_GEMINI_MODELS = ("gemini-3.1-flash-lite",)


def _get_gemini_client(settings: Settings) -> genai.Client:
    """Initialize a Gemini API client using the configured API key."""
    api_key = settings.gemini_api_key.strip()
    if not api_key or api_key.startswith("your-"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gemini API key is not configured on the server.",
        )
    return genai.Client(api_key=api_key)


def _candidate_models(settings: Settings) -> list[str]:
    models = [settings.gemini_model]
    for fallback in FALLBACK_GEMINI_MODELS:
        if fallback not in models:
            models.append(fallback)
    return models


def _is_retryable_model_error(exc: genai_errors.APIError) -> bool:
    code = getattr(exc, "code", None)
    return code in (404, 429, 503)


def generate_grounded_response(
    system_instruction: str,
    prompt: str,
    settings: Settings,
) -> str:
    """Generate a complete response from Gemini for a grounded RAG prompt."""
    client = _get_gemini_client(settings)
    last_exc: genai_errors.APIError | None = None

    for model_name in _candidate_models(settings):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                ),
            )
            return (response.text or "").strip()
        except genai_errors.APIError as exc:
            last_exc = exc
            if getattr(exc, "code", None) == 429:
                time.sleep(2.0)
            if not _is_retryable_model_error(exc):
                break

    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"Gemini API error: {getattr(last_exc, 'message', None) or 'upstream failure'}",
    )


def stream_grounded_response(
    system_instruction: str,
    prompt: str,
    settings: Settings,
) -> Iterator[str]:
    """Stream text deltas from Gemini for real-time chatbot output."""
    client = _get_gemini_client(settings)
    last_exc: genai_errors.APIError | None = None

    for model_name in _candidate_models(settings):
        emitted_any = False
        try:
            stream = client.models.generate_content_stream(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                ),
            )
            for chunk in stream:
                if chunk.text:
                    emitted_any = True
                    yield chunk.text
            return
        except genai_errors.APIError as exc:
            last_exc = exc
            if emitted_any or not _is_retryable_model_error(exc):
                break

    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"Gemini API streaming error: {getattr(last_exc, 'message', None) or 'upstream failure'}",
    )


def generate_structured_json(
    system_instruction: str,
    prompt: str,
    response_schema: type[T],
    settings: Settings,
) -> T:
    """Generate and validate a structured JSON response against a Pydantic schema."""
    client = _get_gemini_client(settings)
    last_exc: Exception | None = None

    for model_name in _candidate_models(settings):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                    response_mime_type="application/json",
                    response_schema=response_schema,
                ),
            )
            raw_text = (response.text or "").strip()
            return response_schema.model_validate_json(raw_text)
        except genai_errors.APIError as exc:
            last_exc = exc
            if getattr(exc, "code", None) == 429:
                time.sleep(2.0)
            if not _is_retryable_model_error(exc):
                break
        except Exception as exc:
            last_exc = exc
            break

    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"Gemini structured evaluation error: {getattr(last_exc, 'message', None) or str(last_exc) or 'upstream failure'}",
    )
