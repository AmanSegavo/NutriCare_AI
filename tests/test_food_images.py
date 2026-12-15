import json
from urllib.parse import parse_qs, urlsplit

import pytest

from frontend import food_images
from frontend.pages import nutrition_consultation


class FakeResponse:
    def __init__(self, content: bytes):
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, size=-1):
        return self.content if size < 0 else self.content[:size]


def test_openverse_search_returns_licensed_attributed_image(monkeypatch):
    food_images.search_openverse_food_image.clear()
    captured = {}
    search_response = {
        "results": [
            {
                "url": (
                    "https://upload.wikimedia.org/wikipedia/commons/1/1b/Ayam.jpg"
                ),
                "foreign_landing_url": (
                    "https://commons.wikimedia.org/wiki/File:Ayam.jpg"
                ),
                "license": "by-sa",
                "license_version": "4.0",
                "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
                "attribution": (
                    '"Ayam goreng" by Test creator is licensed under CC BY-SA 4.0.'
                ),
            }
        ]
    }

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeResponse(json.dumps(search_response).encode("utf-8"))

    monkeypatch.setattr(food_images.urllib.request, "urlopen", fake_urlopen)

    image = food_images.search_openverse_food_image("ayam goreng test")

    assert image == {
        "image_url": (
            "https://upload.wikimedia.org/wikipedia/commons/1/1b/Ayam.jpg"
        ),
        "source_url": "https://commons.wikimedia.org/wiki/File:Ayam.jpg",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "attribution": (
            '"Ayam goreng" by Test creator is licensed under CC BY-SA 4.0.'
        ),
    }
    query = parse_qs(urlsplit(captured["request"].full_url).query)
    assert query["q"] == ["ayam goreng test"]
    assert query["license_type"] == ["commercial"]
    assert query["page_size"] == ["5"]
    assert captured["timeout"] == 12


def test_openverse_search_skips_untrusted_image_urls(monkeypatch):
    food_images.search_openverse_food_image.clear()
    search_response = {
        "results": [
            {
                "url": "https://not-wikimedia.example/image.jpg",
                "foreign_landing_url": (
                    "https://commons.wikimedia.org/wiki/File:Ayam.jpg"
                ),
                "license": "by",
                "license_version": "4.0",
                "license_url": "https://creativecommons.org/licenses/by/4.0/",
                "attribution": "Photo by Test creator.",
            }
        ]
    }
    calls = 0

    def fake_urlopen(request, timeout):
        nonlocal calls
        calls += 1
        return FakeResponse(json.dumps(search_response).encode("utf-8"))

    monkeypatch.setattr(food_images.urllib.request, "urlopen", fake_urlopen)

    assert food_images.search_openverse_food_image("ayam test") is None
    assert calls == 1


def test_openverse_api_failures_are_reported_without_provider_details(monkeypatch):
    food_images.search_openverse_food_image.clear()

    def fail_request(*_args, **_kwargs):
        return FakeResponse(b'{"detail":"provider-specific response"}')

    monkeypatch.setattr(food_images.urllib.request, "urlopen", fail_request)

    with pytest.raises(
        food_images.FoodImageSearchError,
        match="Openverse could not complete the image search",
    ):
        food_images.search_openverse_food_image("ayam test")


def test_food_image_for_question_returns_licensed_image(monkeypatch):
    image = {
        "image_url": "https://upload.wikimedia.org/example.jpg",
        "source_url": "https://commons.wikimedia.org/wiki/File:Ayam.jpg",
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Photo by Test creator.",
    }
    monkeypatch.setattr(
        nutrition_consultation,
        "is_cloudflare_configured",
        lambda: True,
    )
    monkeypatch.setattr(
        nutrition_consultation,
        "extract_food_image_query",
        lambda _question: "Ayam goreng",
    )
    monkeypatch.setattr(
        nutrition_consultation,
        "search_openverse_food_image",
        lambda _food_name: image,
    )

    result, notice = nutrition_consultation.food_image_for_question(
        "Berapa kalori ayam goreng?"
    )

    assert result == {"food_name": "Ayam goreng", **image}
    assert notice is None


def test_food_image_for_question_skips_non_food_queries(monkeypatch):
    monkeypatch.setattr(
        nutrition_consultation,
        "is_cloudflare_configured",
        lambda: True,
    )
    monkeypatch.setattr(
        nutrition_consultation,
        "extract_food_image_query",
        lambda _question: None,
    )

    assert nutrition_consultation.food_image_for_question(
        "Apa target kalori saya?"
    ) == (None, None)


def test_chat_history_renders_food_image_and_attribution(monkeypatch):
    rendered = {}

    class FakeMessage:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    def fake_chat_message(role):
        rendered["role"] = role
        return FakeMessage()

    monkeypatch.setattr(
        nutrition_consultation.st,
        "chat_message",
        fake_chat_message,
    )
    monkeypatch.setattr(
        nutrition_consultation.st,
        "write",
        lambda content: rendered.setdefault("content", content),
    )
    monkeypatch.setattr(
        nutrition_consultation.st,
        "image",
        lambda image_url, **kwargs: rendered.update(
            image_url=image_url,
            caption=kwargs["caption"],
        ),
    )
    monkeypatch.setattr(
        nutrition_consultation.st,
        "caption",
        lambda content: rendered.setdefault("attribution", content),
    )
    monkeypatch.setattr(
        nutrition_consultation.st,
        "markdown",
        lambda content: rendered.setdefault("links", content),
    )

    nutrition_consultation.render_chat_messages(
        [
            {
                "role": "assistant",
                "content": "Ayam goreng adalah...",
                "food_image": {
                    "food_name": "Ayam goreng",
                    "image_url": "https://upload.wikimedia.org/example.jpg",
                    "source_url": "https://commons.wikimedia.org/wiki/File:Ayam.jpg",
                    "license": "CC BY 4.0",
                    "license_url": "https://creativecommons.org/licenses/by/4.0/",
                    "attribution": "Photo by Test creator.",
                },
            }
        ]
    )

    assert rendered["image_url"] == "https://upload.wikimedia.org/example.jpg"
    assert rendered["caption"] == "Ayam goreng"
    assert rendered["attribution"] == "Photo by Test creator."
    assert "CC BY 4.0" in rendered["links"]
