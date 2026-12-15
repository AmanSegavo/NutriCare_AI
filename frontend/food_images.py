"""Licensed food-image previews from Openverse."""

import json
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import urlsplit

import streamlit as st


_OPENVERSE_API = "https://api.openverse.org/v1/images/"
_USER_AGENT = "NutriCareAI/0.1 (licensed food search image previews)"
_MAX_RESPONSE_BYTES = 5 * 1024 * 1024
_LICENSE_LABELS = {
    "by": "CC BY",
    "by-nc": "CC BY-NC",
    "by-nc-nd": "CC BY-NC-ND",
    "by-nc-sa": "CC BY-NC-SA",
    "by-nd": "CC BY-ND",
    "by-sa": "CC BY-SA",
    "cc0": "CC0",
    "pdm": "Public Domain Mark",
}


class FoodImageSearchError(RuntimeError):
    """Openverse search error."""


def _read_url(request: urllib.request.Request, max_bytes: int) -> bytes:
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            data = response.read(max_bytes + 1)
    except urllib.error.HTTPError as error:
        raise FoodImageSearchError(
            f"Openverse returned HTTP {error.code}."
        ) from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise FoodImageSearchError(
            "Openverse is temporarily unavailable."
        ) from error

    if len(data) > max_bytes:
        raise FoodImageSearchError("The Openverse response is too large.")
    return data


def _is_https_url(url: str, expected_host: str | None = None) -> bool:
    parsed = urlsplit(url)
    return (
        parsed.scheme == "https"
        and parsed.hostname is not None
        and (expected_host is None or parsed.hostname == expected_host)
        and parsed.username is None
        and parsed.password is None
    )


@st.cache_data(ttl=86400, show_spinner=False)
def search_openverse_food_image(food_name: str) -> dict[str, str] | None:
    query = food_name.strip()
    if not query:
        raise ValueError("Nama makanan tidak boleh kosong.")
    if len(query) > 120:
        raise ValueError("Nama makanan maksimal 120 karakter.")

    params = urllib.parse.urlencode(
        {
            "format": "json",
            "q": query,
            "page_size": 5,
            "license_type": "commercial",
        }
    )
    request = urllib.request.Request(
        f"{_OPENVERSE_API}?{params}",
        headers={"User-Agent": _USER_AGENT},
    )
    try:
        response_data = json.loads(_read_url(request, _MAX_RESPONSE_BYTES))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise FoodImageSearchError(
            "Openverse returned an invalid image-search response."
        ) from error

    if not isinstance(response_data, dict) or response_data.get("detail"):
        raise FoodImageSearchError(
            "Openverse could not complete the image search."
        )

    results = response_data.get("results")
    if not isinstance(results, list):
        raise FoodImageSearchError(
            "Openverse returned an invalid list of images."
        )

    for result in results:
        if not isinstance(result, dict):
            continue
        image_url = result.get("url")
        source_url = result.get("foreign_landing_url")
        license_slug = result.get("license")
        license_version = result.get("license_version")
        license_url = result.get("license_url")
        attribution = result.get("attribution")
        if not isinstance(image_url, str) or not _is_https_url(
            image_url, "upload.wikimedia.org"
        ):
            continue
        if not isinstance(source_url, str) or not _is_https_url(source_url):
            continue
        if not isinstance(license_slug, str) or not isinstance(
            license_url, str
        ) or not _is_https_url(license_url):
            continue
        if not isinstance(attribution, str) or not attribution.strip():
            continue
        license_name = _LICENSE_LABELS.get(license_slug, license_slug.upper())
        if isinstance(license_version, str) and license_version:
            license_name = f"{license_name} {license_version}"
        return {
            "image_url": image_url,
            "source_url": source_url,
            "license": license_name,
            "license_url": license_url,
            "attribution": attribution.strip(),
        }
    return None
