"""Local food-category inference for the Streamlit MVP."""

import io
import json
import os
import tempfile
from pathlib import Path

import numpy as np
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from frontend.cloudflare_ai import (
    is_cloudflare_configured,
    suggest_food_categories,
)


def rank_categories(
    scores: np.ndarray,
    classes: tuple[str, ...] | list[str],
    limit: int = 3,
) -> list[dict[str, float | str]]:
    values = np.asarray(scores, dtype=float)
    if values.ndim != 1 or len(values) != len(classes):
        raise ValueError("Model scores must have one value per food category.")
    if not np.isfinite(values).all():
        raise ValueError("Model returned non-finite category scores.")
    if limit < 1:
        raise ValueError("limit must be greater than zero.")

    indices = np.argsort(values)[::-1][:limit]
    return [
        {"label": str(classes[index]), "score": float(values[index])}
        for index in indices
    ]


def _vision_settings() -> dict:
    try:
        settings = st.secrets.get("vision", {})
    except StreamlitSecretNotFoundError:
        settings = {}

    return {
        "model_path": os.getenv("NUTRICARE_VISION_MODEL_PATH")
        or settings.get("model_path"),
        "metadata_path": os.getenv("NUTRICARE_VISION_METADATA_PATH")
        or settings.get("metadata_path"),
        "model_file_id": os.getenv("NUTRICARE_VISION_MODEL_FILE_ID")
        or settings.get("model_drive_file_id"),
        "metadata_file_id": os.getenv("NUTRICARE_VISION_METADATA_FILE_ID")
        or settings.get("metadata_drive_file_id"),
    }


def _download_drive_file(file_id: str, filename: str) -> Path:
    import gdown

    cache_dir = Path(tempfile.gettempdir()) / "nutricare_models"
    cache_dir.mkdir(parents=True, exist_ok=True)
    destination = cache_dir / filename
    if destination.is_file() and destination.stat().st_size > 0:
        return destination

    downloaded_path = gdown.download(
        id=file_id,
        output=str(destination),
        quiet=True,
        fuzzy=True,
    )
    if not downloaded_path or not destination.is_file() or destination.stat().st_size == 0:
        raise RuntimeError(f"Could not download the configured model file: {filename}")
    return destination


def _resolve_model_paths() -> tuple[Path, Path] | None:
    settings = _vision_settings()
    model_path_value = settings["model_path"]
    model_file_id = settings["model_file_id"]
    if not model_path_value and not model_file_id:
        return None

    if model_path_value:
        model_path = Path(model_path_value).expanduser()
        if not model_path.is_file():
            raise FileNotFoundError(f"Vision model file not found: {model_path}")
    else:
        model_path = _download_drive_file(str(model_file_id), "food_category_model.keras")

    metadata_path_value = settings["metadata_path"]
    metadata_file_id = settings["metadata_file_id"]
    if metadata_path_value:
        metadata_path = Path(metadata_path_value).expanduser()
        if not metadata_path.is_file():
            raise FileNotFoundError(f"Vision metadata file not found: {metadata_path}")
    elif metadata_file_id:
        metadata_path = _download_drive_file(
            str(metadata_file_id), "food_category_metadata.json"
        )
    else:
        model_tag = model_path.stem.removesuffix("_best")
        metadata_candidates = (
            model_path.with_name(f"{model_tag}_metadata.json"),
            model_path.parent / "food_category_metrics.json",
        )
        metadata_path = next(
            (path for path in metadata_candidates if path.is_file()),
            None,
        )
        if metadata_path is None:
            raise FileNotFoundError(
                "Food-category metadata is required to map model outputs to labels."
            )

    return model_path, metadata_path


@st.cache_resource(show_spinner="Memuat model gambar...")
def _load_model(model_path: str, metadata_path: str):
    import tensorflow as tf

    model = tf.keras.models.load_model(model_path, compile=False)
    metadata = json.loads(Path(metadata_path).read_text(encoding="utf-8"))
    classes = metadata.get("classes")
    if not isinstance(classes, list) or not classes:
        raise ValueError("Food-category metadata must contain a non-empty classes list.")

    output_size = model.output_shape[-1]
    if output_size != len(classes):
        raise ValueError(
            f"Model outputs {output_size} classes but metadata defines {len(classes)}."
        )
    return model, tuple(str(label) for label in classes)


def _read_image(image_bytes: bytes) -> np.ndarray:
    from PIL import Image, ImageOps

    with Image.open(io.BytesIO(image_bytes)) as source:
        if source.width * source.height > 25_000_000:
            raise ValueError("Image dimensions are too large to process safely.")
        image = ImageOps.exif_transpose(source).convert("RGB")
        return np.asarray(image)


def predict_food_categories(
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
    categories: list[str] | None = None,
) -> list[dict[str, float | str | None]] | None:
    """Return category suggestions from Cloudflare AI or the configured local model."""
    image_values = _read_image(image_bytes)
    if is_cloudflare_configured():
        return suggest_food_categories(image_bytes, mime_type, categories or [])

    paths = _resolve_model_paths()
    if paths is None:
        return None

    model_path, metadata_path = paths
    model, classes = _load_model(
        str(model_path),
        str(metadata_path),
    )

    import tensorflow as tf

    input_shape = model.input_shape
    height = int(input_shape[1] or 224)
    width = int(input_shape[2] or 224)
    image_values = tf.image.resize(image_values, [height, width]).numpy()
    scores = model.predict(image_values[None, ...], verbose=0)[0]
    return rank_categories(scores, classes)
