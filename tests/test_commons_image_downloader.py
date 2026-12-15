import pytest

from scripts import download_commons_food_images as downloader


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("File:Es kelapa muda.jpg", True),
        ("File:Drinking glass.gif", True),
        ("File:Kamus Bahasa Indonesia.pdf", False),
        ("File:Video makanan.webm", False),
    ],
)
def test_image_file_title_filters_non_image_commons_pages(title, expected):
    assert downloader.is_image_file_title(title) is expected


def test_image_extension_accepts_gif_thumbnails():
    assert (
        downloader.image_extension(
            "https://thumb.wikimedia.org/path/1200px-glass.gif"
        )
        == ".gif"
    )


def test_candidate_rows_excludes_pdf_thumbnails():
    food = {"food_code": "QR0002", "food_name": "Air kelapa"}
    metadata = {
        "LicenseShortName": {"value": "CC BY 4.0"},
        "LicenseUrl": {"value": "https://creativecommons.org/licenses/by/4.0/"},
        "Artist": {"value": "Example artist"},
    }
    pages = [
        {
            "title": "File:Food dictionary.pdf",
            "index": 1,
            "imageinfo": [
                {
                    "mime": "application/pdf",
                    "thumburl": "https://thumb.wikimedia.org/page1.jpg",
                    "extmetadata": metadata,
                }
            ],
        },
        {
            "title": "File:Coconut drink.jpg",
            "index": 2,
            "imageinfo": [
                {
                    "mime": "image/jpeg",
                    "thumburl": "https://thumb.wikimedia.org/coconut.jpg",
                    "extmetadata": metadata,
                }
            ],
        },
    ]

    candidates = downloader.candidate_rows(food, pages)

    assert [candidate["commons_title"] for candidate in candidates] == [
        "File:Coconut drink.jpg"
    ]


def test_download_hosts_include_current_commons_thumbnail_host():
    assert "thumb.wikimedia.org" in downloader.ALLOWED_DOWNLOAD_HOSTS
    assert "upload.wikimedia.org" in downloader.ALLOWED_DOWNLOAD_HOSTS
