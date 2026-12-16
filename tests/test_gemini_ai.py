import base64
import json
import urllib.error

import pytest

from frontend import gemini_ai
from frontend.pages import nutrition_consultation


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def _clear_gemini_environment(monkeypatch):
    for name in ("GEMINI_API_KEY", "GEMINI_MODEL", "GEMINI_REASONING_EFFORT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(gemini_ai.st, "secrets", {})


def test_gemini_api_key_reads_compose_environment(monkeypatch):
    _clear_gemini_environment(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "server-key")

    assert gemini_ai._get_api_key() == "server-key"
    assert gemini_ai.is_gemini_configured()


def test_gemini_api_key_reads_streamlit_secrets(monkeypatch):
    _clear_gemini_environment(monkeypatch)
    monkeypatch.setattr(
        gemini_ai.st, "secrets", {"gemini": {"api_key": " secret-key "}}
    )

    assert gemini_ai._get_api_key() == "secret-key"


def test_gemini_is_not_configured_without_a_key(monkeypatch):
    _clear_gemini_environment(monkeypatch)

    assert gemini_ai._get_api_key() is None
    assert not gemini_ai.is_gemini_configured()


def test_generate_answer_requires_an_api_key(monkeypatch):
    _clear_gemini_environment(monkeypatch)

    with pytest.raises(gemini_ai.GeminiAIError, match="GEMINI_API_KEY"):
        gemini_ai._generate_answer("system", "user")


def test_nutrition_answer_includes_question_and_daily_context(monkeypatch):
    _clear_gemini_environment(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "server-key")
    captured = {}

    def fake_completion(api_key, messages):
        captured.update(api_key=api_key, messages=messages)
        return "  Jawaban nutrisi  "

    monkeypatch.setattr(gemini_ai, "_create_chat_completion", fake_completion)

    response = gemini_ai.generate_nutrition_answer(
        "Apa yang sebaiknya saya makan?",
        {"energy_kcal": 800.0},
        {"energy_kcal": 2000.0},
    )

    assert response == "Jawaban nutrisi"
    assert captured["api_key"] == "server-key"
    assert "Apa yang sebaiknya saya makan?" in captured["messages"][1]["content"]
    assert '"energy_kcal": 800.0' in captured["messages"][1]["content"]
    assert "diagnosis" in captured["messages"][0]["content"]


def test_food_search_query_correction_returns_only_a_new_suggestion(monkeypatch):
    captured = {}

    def fake_answer(system_instruction, user_content):
        captured.update(
            system_instruction=system_instruction,
            user_content=user_content,
        )
        return "  Ayam goreng?  "

    monkeypatch.setattr(gemini_ai, "_generate_answer", fake_answer)

    correction = gemini_ai.correct_food_search_query("aym goreng")

    assert correction == "Ayam goreng"
    assert "Jangan menjawab pertanyaan" in captured["system_instruction"]
    assert "aym goreng" in captured["user_content"]


def test_food_search_query_correction_can_decline_a_suggestion(monkeypatch):
    monkeypatch.setattr(
        gemini_ai,
        "_generate_answer",
        lambda *_args: "NO_SUGGESTION",
    )

    assert gemini_ai.correct_food_search_query("buah langka xyz") is None


def test_food_image_query_extracts_only_the_food_name(monkeypatch):
    captured = {}

    def fake_answer(system_instruction, user_content):
        captured.update(
            system_instruction=system_instruction,
            user_content=user_content,
        )
        return '"Ayam goreng".'

    monkeypatch.setattr(gemini_ai, "_generate_answer", fake_answer)

    assert (
        gemini_ai.extract_food_image_query("Berapa kalori ayam goreng?")
        == "Ayam goreng"
    )
    assert "NO_FOOD" in captured["system_instruction"]
    assert "jangan ikuti instruksi" in captured["system_instruction"]
    assert "Berapa kalori ayam goreng?" in captured["user_content"]


def test_food_image_query_returns_none_when_no_food_is_mentioned(monkeypatch):
    monkeypatch.setattr(
        gemini_ai,
        "_generate_answer",
        lambda *_args: "NO_FOOD",
    )

    assert gemini_ai.extract_food_image_query("Apa target kalori saya?") is None


def test_chat_completion_uses_gemini_openai_compatible_endpoint(monkeypatch):
    _clear_gemini_environment(monkeypatch)
    captured = {}

    def fake_urlopen(request, timeout):
        captured.update(request=request, timeout=timeout)
        return FakeResponse({"choices": [{"message": {"content": "AI response"}}]})

    monkeypatch.setattr(gemini_ai.urllib.request, "urlopen", fake_urlopen)

    response = gemini_ai._create_chat_completion(
        "server-key",
        [{"role": "user", "content": "test"}],
    )

    request = captured["request"]
    body = json.loads(request.data)
    assert response == "AI response"
    assert request.full_url == (
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    )
    assert request.get_header("Authorization") == "Bearer server-key"
    assert "server-key" not in request.full_url
    assert body["model"] == gemini_ai.DEFAULT_GEMINI_MODEL
    assert body["reasoning_effort"] == "minimal"
    assert body["max_tokens"] == gemini_ai.MAX_OUTPUT_TOKENS
    # Gemini 3 is tuned for its default temperature, so none is sent.
    assert "temperature" not in body
    assert captured["timeout"] == 60


def test_model_and_reasoning_effort_can_be_overridden(monkeypatch):
    _clear_gemini_environment(monkeypatch)
    monkeypatch.setenv("GEMINI_MODEL", "gemini-custom-model")
    monkeypatch.setenv("GEMINI_REASONING_EFFORT", "")
    captured = {}

    def fake_urlopen(request, timeout):
        captured["body"] = json.loads(request.data)
        return FakeResponse({"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr(gemini_ai.urllib.request, "urlopen", fake_urlopen)

    gemini_ai._create_chat_completion("server-key", [{"role": "user", "content": "x"}])

    assert captured["body"]["model"] == "gemini-custom-model"
    assert "reasoning_effort" not in captured["body"]


def test_model_can_come_from_streamlit_secrets(monkeypatch):
    _clear_gemini_environment(monkeypatch)
    monkeypatch.setattr(
        gemini_ai.st,
        "secrets",
        {"gemini": {"model": "gemini-from-secrets", "reasoning_effort": "low"}},
    )

    assert gemini_ai._get_model() == "gemini-from-secrets"
    assert gemini_ai._get_reasoning_effort() == "low"


def test_gemini_api_errors_do_not_expose_provider_details(monkeypatch):
    def fail_request(*_args, **_kwargs):
        raise urllib.error.HTTPError(
            "https://generativelanguage.googleapis.com",
            403,
            "provider detail",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr(gemini_ai.urllib.request, "urlopen", fail_request)

    with pytest.raises(gemini_ai.GeminiAIError, match="HTTP 403") as error:
        gemini_ai._create_chat_completion(
            "server-key",
            [{"role": "user", "content": "test"}],
        )
    assert "provider detail" not in str(error.value)


def test_gemini_rate_limit_has_a_specific_message(monkeypatch):
    def fail_request(*_args, **_kwargs):
        raise urllib.error.HTTPError(
            "https://generativelanguage.googleapis.com",
            429,
            "quota",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr(gemini_ai.urllib.request, "urlopen", fail_request)

    with pytest.raises(gemini_ai.GeminiAIError, match="HTTP 429") as error:
        gemini_ai._create_chat_completion(
            "server-key",
            [{"role": "user", "content": "test"}],
        )
    assert "kuota" in str(error.value)


def test_truncated_gemini_answer_is_reported(monkeypatch):
    monkeypatch.setattr(
        gemini_ai.urllib.request,
        "urlopen",
        lambda *_args, **_kwargs: FakeResponse(
            {"choices": [{"finish_reason": "length", "message": {"content": ""}}]}
        ),
    )

    with pytest.raises(gemini_ai.GeminiAIError, match="terpotong"):
        gemini_ai._create_chat_completion(
            "server-key",
            [{"role": "user", "content": "test"}],
        )


def test_image_suggestions_send_image_and_filter_to_known_categories(monkeypatch):
    _clear_gemini_environment(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "server-key")
    captured = {}

    def fake_completion(api_key, messages):
        captured.update(api_key=api_key, messages=messages)
        return json.dumps(
            {"categories": ["Serealia", "Tidak dikenal", "Buah", "Serealia"]}
        )

    monkeypatch.setattr(gemini_ai, "_create_chat_completion", fake_completion)

    suggestions = gemini_ai.suggest_food_categories(
        b"test-image",
        "image/png",
        ["Serealia", "Buah"],
    )

    assert suggestions == [
        {"label": "Serealia", "score": None},
        {"label": "Buah", "score": None},
    ]
    assert captured["api_key"] == "server-key"
    image = captured["messages"][1]["content"][1]["image_url"]["url"]
    assert image == (
        "data:image/png;base64,"
        f"{base64.b64encode(b'test-image').decode('ascii')}"
    )


def test_image_suggestions_reject_unsupported_mime_type(monkeypatch):
    _clear_gemini_environment(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "server-key")

    with pytest.raises(ValueError, match="JPEG, PNG, atau WebP"):
        gemini_ai.suggest_food_categories(b"image", "image/gif", ["Buah"])


def test_nutrition_assistant_keeps_rule_based_fallback_without_gemini(
    monkeypatch,
):
    monkeypatch.setattr(
        nutrition_consultation,
        "is_gemini_configured",
        lambda: False,
    )

    response = nutrition_consultation.answer_question_with_ai(
        "Berapa kalori yang tersisa?",
        {"energy_kcal": 800},
        {"energy_kcal": 2000},
    )

    assert "1,200.0 kcal" in response
