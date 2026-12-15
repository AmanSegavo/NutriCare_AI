import base64
import json
import urllib.error

import pytest

from frontend import cloudflare_ai
from frontend.pages import nutrition_consultation


def test_cloudflare_credentials_read_compose_environment(monkeypatch):
    monkeypatch.setattr(cloudflare_ai.st, "secrets", {})
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "server-token")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account-id")

    assert cloudflare_ai._get_credentials() == ("server-token", "account-id")
    assert cloudflare_ai.is_cloudflare_configured()


def test_nutrition_answer_includes_question_and_daily_context(monkeypatch):
    monkeypatch.setattr(cloudflare_ai.st, "secrets", {})
    monkeypatch.setenv("API_KEY", "server-token")
    monkeypatch.setenv("ID", "account-id")
    captured = {}

    def fake_completion(api_token, account_id, messages):
        captured.update(
            api_token=api_token,
            account_id=account_id,
            messages=messages,
        )
        return "  Jawaban nutrisi  "

    monkeypatch.setattr(cloudflare_ai, "_create_chat_completion", fake_completion)

    response = cloudflare_ai.generate_nutrition_answer(
        "Apa yang sebaiknya saya makan?",
        {"energy_kcal": 800.0},
        {"energy_kcal": 2000.0},
    )

    assert response == "Jawaban nutrisi"
    assert captured["api_token"] == "server-token"
    assert captured["account_id"] == "account-id"
    assert "Apa yang sebaiknya saya makan?" in captured["messages"][1]["content"]
    assert '"energy_kcal": 800.0' in captured["messages"][1]["content"]
    assert "diagnosis" in captured["messages"][0]["content"]


def test_chat_completion_uses_cloudflare_openai_compatible_endpoint(monkeypatch):
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return json.dumps(
                {"choices": [{"message": {"content": "AI response"}}]}
            ).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured.update(request=request, timeout=timeout)
        return FakeResponse()

    monkeypatch.setattr(cloudflare_ai.urllib.request, "urlopen", fake_urlopen)

    response = cloudflare_ai._create_chat_completion(
        "server-token",
        "account-id",
        [{"role": "user", "content": "test"}],
    )

    assert response == "AI response"
    assert captured["request"].full_url == (
        "https://api.cloudflare.com/client/v4/accounts/"
        "account-id/ai/v1/chat/completions"
    )
    assert captured["request"].get_header("Authorization") == "Bearer server-token"
    assert json.loads(captured["request"].data)["model"] == cloudflare_ai.CLOUDFLARE_MODEL
    assert captured["timeout"] == 60


def test_cloudflare_api_errors_do_not_expose_provider_details(monkeypatch):
    def fail_request(*_args, **_kwargs):
        raise urllib.error.HTTPError(
            "https://api.cloudflare.com",
            403,
            "provider detail",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr(cloudflare_ai.urllib.request, "urlopen", fail_request)

    with pytest.raises(cloudflare_ai.CloudflareAIError, match="HTTP 403") as error:
        cloudflare_ai._create_chat_completion(
            "server-token",
            "account-id",
            [{"role": "user", "content": "test"}],
        )
    assert "provider detail" not in str(error.value)


def test_image_suggestions_send_image_and_filter_to_known_categories(monkeypatch):
    monkeypatch.setattr(cloudflare_ai.st, "secrets", {})
    monkeypatch.setenv("API_KEY", "server-token")
    monkeypatch.setenv("ID", "account-id")
    captured = {}

    def fake_completion(api_token, account_id, messages):
        captured.update(
            api_token=api_token,
            account_id=account_id,
            messages=messages,
        )
        return json.dumps(
            {"categories": ["Serealia", "Tidak dikenal", "Buah", "Serealia"]}
        )

    monkeypatch.setattr(cloudflare_ai, "_create_chat_completion", fake_completion)

    suggestions = cloudflare_ai.suggest_food_categories(
        b"test-image",
        "image/png",
        ["Serealia", "Buah"],
    )

    assert suggestions == [
        {"label": "Serealia", "score": None},
        {"label": "Buah", "score": None},
    ]
    assert captured["api_token"] == "server-token"
    assert captured["account_id"] == "account-id"
    image = captured["messages"][1]["content"][1]["image_url"]["url"]
    assert image == (
        "data:image/png;base64,"
        f"{base64.b64encode(b'test-image').decode('ascii')}"
    )


def test_image_suggestions_reject_unsupported_mime_type(monkeypatch):
    monkeypatch.setattr(cloudflare_ai.st, "secrets", {})
    monkeypatch.setenv("API_KEY", "server-token")
    monkeypatch.setenv("ID", "account-id")

    with pytest.raises(ValueError, match="JPEG, PNG, atau WebP"):
        cloudflare_ai.suggest_food_categories(b"image", "image/gif", ["Buah"])


def test_nutrition_assistant_keeps_rule_based_fallback_without_cloudflare(
    monkeypatch,
):
    monkeypatch.setattr(
        nutrition_consultation,
        "is_cloudflare_configured",
        lambda: False,
    )

    response = nutrition_consultation.answer_question_with_ai(
        "Berapa kalori yang tersisa?",
        {"energy_kcal": 800},
        {"energy_kcal": 2000},
    )

    assert "1,200.0 kcal" in response
