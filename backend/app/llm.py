"""LLM + embedding access. `GeminiClient` is the production implementation; tests inject a fake."""

from __future__ import annotations

import logging
import re
import time
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

EmbeddingTask = str  # "RETRIEVAL_DOCUMENT" | "RETRIEVAL_QUERY"


class LLMNotConfiguredError(RuntimeError):
    """Raised when an endpoint needs the LLM but no API key is configured."""


class LLMError(RuntimeError):
    """Raised when the LLM call fails or returns output that does not match the schema."""


class LLMClient(Protocol):
    model_name: str

    def generate_json(self, prompt: str, schema: type[T], system: str) -> T: ...

    def embed(self, texts: list[str], task: EmbeddingTask) -> list[list[float]]: ...

    def generate_text_with_image(
        self, prompt: str, image_bytes: bytes, mime_type: str = "image/png", system: str = ""
    ) -> str: ...


def _extract_retry_delay(exc: Exception) -> float | None:
    """Parse server-suggested retry delay (in seconds) from a Gemini 429 error."""
    msg = str(exc)
    match = re.search(r"retry in\s+([0-9]+(?:\.[0-9]+)?)s", msg, re.IGNORECASE)
    if not match:
        match = re.search(r"['\"]retryDelay['\"]:\s*['\"]([0-9]+(?:\.[0-9]+)?)s['\"]", msg, re.IGNORECASE)
    if not match:
        return None
    return float(match.group(1))


def _is_rate_limit_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "429" in msg or "resource_exhausted" in msg or "quota exceeded" in msg


def _is_daily_quota_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "perday" in msg or "per_day" in msg or "daily" in msg


def _is_model_not_found_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "404" in msg or "not_found" in msg or "no longer available" in msg


def _format_auth_or_permission_error(exc: Exception) -> str | None:
    msg = str(exc).lower()
    if "consumer_suspended" in msg or "has been suspended" in msg:
        return (
            "Your Gemini API key's Google Cloud project has been suspended by Google (403 CONSUMER_SUSPENDED). "
            "Create a new API key from an active project at https://aistudio.google.com/apikey (starts with AIza...), "
            "update GEMINI_API_KEY in Vercel Environment Variables, and redeploy."
        )
    if "api_key_invalid" in msg or "api key not valid" in msg or "invalid api key" in msg or "401 " in msg:
        return (
            "Configured GEMINI_API_KEY is invalid or unauthorized. "
            "Update GEMINI_API_KEY in Vercel Environment Variables with a valid key from "
            "https://aistudio.google.com/apikey and redeploy."
        )
    if "403 " in msg or "permission_denied" in msg:
        return (
            "Gemini API permission denied (403). Your GEMINI_API_KEY project may be suspended or missing required API access. "
            "Generate a standard API key (AIza...) at https://aistudio.google.com/apikey, "
            "update GEMINI_API_KEY in Vercel Environment Variables, and redeploy."
        )
    return None


class GeminiClient:
    """Thin wrapper around the google-genai SDK with structured output and simple retries."""

    _EMBED_BATCH = 50
    _ATTEMPTS = 3
    _RATE_LIMIT_ATTEMPTS = 6

    FALLBACK_MODELS = ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash")
    AI_STUDIO_EMBEDDING_FALLBACKS = ("gemini-embedding-001", "text-embedding-004")
    VERTEX_EMBEDDING_FALLBACKS = ("text-embedding-005", "text-embedding-004", "gemini-embedding-001")

    def __init__(self, api_key: str, model: str, embedding_model: str, embedding_dimensions: int):
        # Imported lazily so the rest of the app (and the tests) never touch the SDK.
        from google import genai
        from google.genai import types

        api_key = api_key.strip()
        self._genai_types = types
        self._is_vertex = api_key.startswith("AQ.")
        client_kwargs = {"api_key": api_key, "http_options": types.HttpOptions(timeout=30000)}
        if self._is_vertex:
            client_kwargs["vertexai"] = True
        self._client = genai.Client(**client_kwargs)
        self.model_name = model
        self._embedding_model = embedding_model
        self._embedding_dimensions = embedding_dimensions

    def _retry(self, fn, what: str, fast_fail_on_not_found: bool = False):
        last_exc: Exception | None = None
        max_attempts = self._ATTEMPTS
        attempt = 0
        while attempt < max_attempts:
            attempt += 1
            try:
                return fn()
            except Exception as exc:  # SDK raises a variety of transport/API errors
                auth_msg = _format_auth_or_permission_error(exc)
                if auth_msg is not None:
                    logger.warning("Gemini %s failed with auth/permission error (no retry): %s", what, exc)
                    raise LLMError(auth_msg) from exc
                if fast_fail_on_not_found and _is_model_not_found_error(exc):
                    raise
                last_exc = exc
                if _is_rate_limit_error(exc):
                    if _is_daily_quota_error(exc):
                        raise LLMError(
                            f"Gemini {what} daily quota exceeded. Please upgrade your plan or try again tomorrow."
                        ) from exc
                    max_attempts = self._RATE_LIMIT_ATTEMPTS
                    if attempt < max_attempts:
                        suggested = _extract_retry_delay(exc)
                        wait_s = min(max((suggested + 1.5) if suggested is not None else 20.0, 5.0), 65.0)
                        logger.warning(
                            "Gemini %s hit rate limit (attempt %d/%d); waiting %.1fs before retry",
                            what,
                            attempt,
                            max_attempts,
                            wait_s,
                        )
                        time.sleep(wait_s)
                        continue
                else:
                    logger.warning("Gemini %s failed (attempt %d/%d): %s", what, attempt, max_attempts, exc)
                    if attempt < max_attempts:
                        time.sleep(1.5 * attempt)
                        continue
        raise LLMError(f"Gemini {what} failed: {last_exc}") from last_exc

    def generate_json(self, prompt: str, schema: type[T], system: str) -> T:
        types = self._genai_types
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
        )

        candidate_models = [self.model_name] + [m for m in self.FALLBACK_MODELS if m != self.model_name]
        last_exc: Exception | None = None

        for model in candidate_models:
            for attempt in range(1, 3):
                try:
                    response = self._client.models.generate_content(model=model, contents=prompt, config=config)
                    if isinstance(response.parsed, schema):
                        return response.parsed
                    if not response.text:
                        raise LLMError("Gemini returned an empty response")
                    try:
                        return schema.model_validate_json(response.text)
                    except ValidationError as exc:
                        raise LLMError(f"Gemini response did not match {schema.__name__}: {exc}") from exc
                except Exception as exc:
                    auth_msg = _format_auth_or_permission_error(exc)
                    if auth_msg is not None:
                        logger.warning("Gemini generation (%s) failed with auth/permission error (no retry): %s", schema.__name__, exc)
                        raise LLMError(auth_msg) from exc
                    last_exc = exc
                    logger.warning("Gemini generation (%s) with model %s failed (attempt %d/2): %s", schema.__name__, model, attempt, exc)
                    if _is_model_not_found_error(exc):
                        break  # Immediately advance to next fallback model
                    time.sleep(1.0 * attempt)

        raise LLMError(f"Gemini generation ({schema.__name__}) failed across all fallback models: {last_exc}") from last_exc

    def generate_text_with_image(
        self, prompt: str, image_bytes: bytes, mime_type: str = "image/png", system: str = ""
    ) -> str:
        types = self._genai_types
        config = types.GenerateContentConfig(
            system_instruction=system if system else None,
        )
        part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)

        candidate_models = [self.model_name] + [m for m in self.FALLBACK_MODELS if m != self.model_name]
        last_exc: Exception | None = None

        for model in candidate_models:
            for attempt in range(1, 3):
                try:
                    response = self._client.models.generate_content(
                        model=model,
                        contents=[part, prompt],
                        config=config,
                    )
                    return (response.text or "").strip()
                except Exception as exc:
                    auth_msg = _format_auth_or_permission_error(exc)
                    if auth_msg is not None:
                        logger.warning("Gemini vision OCR failed with auth/permission error (no retry): %s", exc)
                        raise LLMError(auth_msg) from exc
                    last_exc = exc
                    logger.warning("Gemini vision OCR with model %s failed (attempt %d/2): %s", model, attempt, exc)
                    if _is_model_not_found_error(exc):
                        break
                    time.sleep(1.0 * attempt)

        raise LLMError(f"Gemini vision OCR text generation failed across all fallback models: {last_exc}") from last_exc

    def _embedding_candidate_models(self) -> list[str]:
        if self._is_vertex:
            raw = (
                [self._embedding_model, *self.VERTEX_EMBEDDING_FALLBACKS]
                if self._embedding_model != "gemini-embedding-001"
                else [*self.VERTEX_EMBEDDING_FALLBACKS]
            )
        else:
            raw = [self._embedding_model, *self.AI_STUDIO_EMBEDDING_FALLBACKS]
        return list(dict.fromkeys(m for m in raw if m))

    def embed(self, texts: list[str], task: EmbeddingTask) -> list[list[float]]:
        types = self._genai_types
        vectors: list[list[float]] = []
        candidate_models = self._embedding_candidate_models()
        active_model: str | None = None

        for start in range(0, len(texts), self._EMBED_BATCH):
            batch = texts[start : start + self._EMBED_BATCH]
            config = types.EmbedContentConfig(task_type=task, output_dimensionality=self._embedding_dimensions)
            models_to_try = (
                [active_model] + [m for m in candidate_models if m != active_model]
                if active_model
                else candidate_models
            )
            last_exc: Exception | None = None
            result = None

            for model in models_to_try:
                def call(batch=batch, config=config, model=model):
                    return self._client.models.embed_content(model=model, contents=batch, config=config)

                try:
                    result = self._retry(call, "embedding", fast_fail_on_not_found=True)
                    active_model = model
                    break
                except LLMError:
                    raise
                except Exception as exc:
                    last_exc = exc
                    if _is_model_not_found_error(exc):
                        logger.warning("Gemini embedding model %s not found; trying next fallback", model)
                        continue
                    raise LLMError(f"Gemini embedding failed: {exc}") from exc

            if result is None:
                raise LLMError(f"Gemini embedding failed across all fallback models: {last_exc}") from last_exc
            vectors.extend(list(e.values) for e in result.embeddings)
        return vectors
