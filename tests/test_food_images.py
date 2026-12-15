import json
from urllib.parse import parse_qs, urlsplit

import pytest

from frontend import food_images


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
