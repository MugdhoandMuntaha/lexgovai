"""Unit tests for GeminiClient auth fail-fast, model/embedding fallbacks, and model config."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from pydantic import BaseModel

from app.config import get_settings
from app.llm import GeminiClient, LLMError


class _DummySchema(BaseModel):
    ok: bool


def _make_client_with_models(mock_models, api_key: str = "AQ.fake-test-key", embedding_model: str = "gemini-embedding-001") -> GeminiClient:
    fake_types = SimpleNamespace(
        HttpOptions=lambda **kwargs: kwargs,
        GenerateContentConfig=lambda **kwargs: kwargs,
        EmbedContentConfig=lambda **kwargs: kwargs,
        Part=SimpleNamespace(from_bytes=lambda **kwargs: kwargs),
    )
    fake_genai = SimpleNamespace(
        Client=lambda **kwargs: SimpleNamespace(models=mock_models, init_kwargs=kwargs),
        types=fake_types,
    )
    with patch.dict("sys.modules", {"google": SimpleNamespace(genai=fake_genai), "google.genai": fake_genai, "google.genai.types": fake_types}):
        return GeminiClient(
            api_key=api_key,
            model="gemini-3.5-flash-lite",
            embedding_model=embedding_model,
            embedding_dimensions=768,
        )


def test_consumer_suspended_fails_fast_in_embed_and_generate_json():
    calls = {"embed": 0, "gen": 0}
    suspended_err = RuntimeError(
        "403 PERMISSION_DENIED. {'error': {'code': 403, 'message': \"Permission denied: Consumer 'projects/123456' has been suspended.\", "
        "'status': 'PERMISSION_DENIED', 'details': [{'reason': 'CONSUMER_SUSPENDED'}]}}"
    )

    class _MockModels:
        def embed_content(self, **kwargs):
            calls["embed"] += 1
            raise suspended_err

        def generate_content(self, **kwargs):
            calls["gen"] += 1
            raise suspended_err

    client = _make_client_with_models(_MockModels())

    with pytest.raises(LLMError) as emb_exc:
        client.embed(["hello"], "RETRIEVAL_DOCUMENT")
    assert calls["embed"] == 1
    assert "aistudio.google.com/apikey" in str(emb_exc.value)
    assert "GEMINI_API_KEY" in str(emb_exc.value)
    assert "CONSUMER_SUSPENDED" in str(emb_exc.value)

    with pytest.raises(LLMError) as gen_exc:
        client.generate_json("hi", _DummySchema, "sys")
    assert calls["gen"] == 1
    assert "aistudio.google.com/apikey" in str(gen_exc.value)
    assert "GEMINI_API_KEY" in str(gen_exc.value)


def test_api_key_invalid_fails_fast():
    calls = {"embed": 0}

    class _MockModels:
        def embed_content(self, **kwargs):
            calls["embed"] += 1
            raise RuntimeError("400 INVALID_ARGUMENT: API_KEY_INVALID. API key not valid.")

    client = _make_client_with_models(_MockModels())
    with pytest.raises(LLMError) as exc:
        client.embed(["hello"], "RETRIEVAL_QUERY")
    assert calls["embed"] == 1
    assert "invalid or unauthorized" in str(exc.value).lower()
    assert "GEMINI_API_KEY" in str(exc.value)


def test_aq_keys_use_ai_studio_endpoint_not_vertex():
    captured: list[dict] = []

    def _fake_client(**kwargs):
        captured.append(kwargs)
        return SimpleNamespace(models=SimpleNamespace())

    fake_types = SimpleNamespace(
        HttpOptions=lambda **kwargs: kwargs,
        GenerateContentConfig=lambda **kwargs: kwargs,
        EmbedContentConfig=lambda **kwargs: kwargs,
        Part=SimpleNamespace(from_bytes=lambda **kwargs: kwargs),
    )
    fake_genai = SimpleNamespace(Client=_fake_client, types=fake_types)

    with patch.dict("sys.modules", {"google": SimpleNamespace(genai=fake_genai), "google.genai": fake_genai, "google.genai.types": fake_types}):
        GeminiClient("AQ.fake-ai-studio-key", "gemini-3.5-flash-lite", "gemini-embedding-001", 768)

    assert "vertexai" not in captured[0]


def test_embed_falls_back_on_404_model_without_retrying_missing_model():
    tried_models: list[str] = []

    class _MockModels:
        def embed_content(self, model, contents, config):
            tried_models.append(model)
            if model == "gemini-embedding-001":
                raise RuntimeError("404 Not Found: model not found")
            return SimpleNamespace(embeddings=[SimpleNamespace(values=[0.1, 0.2]) for _ in contents])

    client = _make_client_with_models(_MockModels(), embedding_model="gemini-embedding-001")
    vecs = client.embed(["doc one", "doc two"], "RETRIEVAL_DOCUMENT")

    assert tried_models == ["gemini-embedding-001", "text-embedding-004"]
    assert vecs == [[0.1, 0.2], [0.1, 0.2]]


def test_get_settings_normalizes_deprecated_gemini_model_names(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    assert get_settings().gemini_model == "gemini-3.5-flash-lite"

    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.8-flash")
    assert get_settings().gemini_model == "gemini-3.8-flash"


def test_embed_falls_back_to_local_hash_on_daily_quota_429():
    calls = {"embed": 0}

    class _MockModels:
        def embed_content(self, **kwargs):
            calls["embed"] += 1
            raise RuntimeError("429 RESOURCE_EXHAUSTED: EmbedContentRequestsPerDayPerProjectPerModel-FreeTier exceeded")

    client = _make_client_with_models(_MockModels())
    docs = client.embed(["VAT return filing deadline Mushak-6.3", "maternity leave 120 days"], "RETRIEVAL_DOCUMENT")
    assert calls["embed"] == 1
    assert client._use_local_embed is True
    assert len(docs) == 2 and len(docs[0]) == 768

    # Subsequent query uses the same local deterministic vector space with zero API calls
    q = client.embed(["VAT return filing deadline"], "RETRIEVAL_QUERY")[0]
    assert calls["embed"] == 1
    cos_vat = sum(a * b for a, b in zip(q, docs[0]))
    cos_mat = sum(a * b for a, b in zip(q, docs[1]))
    assert cos_vat > cos_mat

