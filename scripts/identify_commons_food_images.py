"""Audit approved Commons food images with local SigLIP2 and YOLO models."""

import argparse
import csv
import hashlib
import json
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DRIVE_MOUNT = Path(os.getenv("NUTRICARE_DRIVE_MOUNT", "/mnt/nutricare-data"))
DEFAULT_OUTPUT_DIR = DRIVE_MOUNT / "BACKUP" / "Dataset Gambar Makanan"
DEFAULT_MANIFEST = DEFAULT_OUTPUT_DIR / "commons_candidates_review.xlsx"
DEFAULT_DATASET = ROOT / "data" / "sample" / "tkpi_2026_clean.csv"
DEFAULT_MODEL = "google/siglip2-base-patch16-224"
AUDIT_FIELDS = [
    "food_code",
    "expected_label",
    "commons_title",
    "file_page_url",
    "license",
    "local_path",
    "yolo_objects",
    "siglip_top1_code",
    "siglip_top1_label",
    "siglip_top1_similarity",
    "expected_label_rank",
    "expected_label_similarity",
    "siglip_top5",
    "audit_result",
    "model_id",
    "details",
]


def available_memory_gb() -> float | None:
    meminfo = Path("/proc/meminfo")
    if not meminfo.exists():
        return None
    with meminfo.open(encoding="utf-8") as file:
        for line in file:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024 / 1024
    return None


def load_foods(dataset_path: Path) -> list[dict]:
    with dataset_path.open(encoding="utf-8-sig", newline="") as file:
        foods = list(csv.DictReader(file))
    if not foods:
        raise SystemExit(f"Tidak ada label makanan dalam {dataset_path}")
    return foods


def read_downloaded_images(manifest: Path, image_root: Path) -> list[dict]:
    try:
        from openpyxl import load_workbook
    except ImportError as error:
        raise SystemExit(
            "Membaca spreadsheet memerlukan openpyxl; "
            "pasang dengan: python -m pip install openpyxl"
        ) from error

    if not manifest.is_file():
        raise SystemExit(f"Spreadsheet persetujuan tidak ditemukan: {manifest}")
    workbook = load_workbook(manifest, read_only=True, data_only=True)
    if "Kandidat Gambar" not in workbook.sheetnames:
        raise SystemExit("Sheet 'Kandidat Gambar' tidak ditemukan.")
    worksheet = workbook["Kandidat Gambar"]
    header_row = next(worksheet.iter_rows(min_row=1, max_row=1, values_only=True))
    headers = {
        str(value): index
        for index, value in enumerate(header_row)
        if value is not None
    }
    required = {
        "approved",
        "status",
        "food_code",
        "food_name",
        "commons_title",
        "file_page_url",
        "license",
        "local_path",
    }
    missing = required - set(headers)
    if missing:
        raise SystemExit(f"Kolom wajib tidak ditemukan: {sorted(missing)}")

    allowed_root = image_root.resolve()
    images = []
    for values in worksheet.iter_rows(min_row=2, values_only=True):
        row = {
            field: values[index] if index < len(values) else None
            for field, index in headers.items()
        }
        approved = str(row.get("approved") or "").strip().casefold()
        status = str(row.get("status") or "").strip()
        if approved not in {"yes", "y", "true", "1"}:
            continue
        if status not in {"downloaded", "already_exists"}:
            continue

        image_path = Path(str(row.get("local_path") or "")).expanduser()
        try:
            resolved_path = image_path.resolve(strict=True)
            resolved_path.relative_to(allowed_root)
        except (OSError, ValueError):
            print(
                f"[SKIP] Path gambar tidak valid/tidak ada di folder dataset: "
                f"{image_path}",
                file=sys.stderr,
            )
            continue
        if not resolved_path.is_file():
            print(f"[SKIP] Bukan file gambar: {resolved_path}", file=sys.stderr)
            continue
        images.append(
            {
                "food_code": str(row["food_code"]),
                "expected_label": str(row["food_name"]),
                "commons_title": str(row.get("commons_title") or ""),
                "file_page_url": str(row.get("file_page_url") or ""),
                "license": str(row.get("license") or ""),
                "local_path": str(resolved_path),
            }
        )
    workbook.close()
    return images


def audit_key(row: dict) -> tuple[str, str]:
    return row.get("food_code", ""), row.get("local_path", "")


def completed_keys(output_path: Path) -> set[tuple[str, str]]:
    if not output_path.exists():
        return set()
    with output_path.open(encoding="utf-8-sig", newline="") as file:
        return {
            audit_key(row)
            for row in csv.DictReader(file)
            if row.get("audit_result") in {"MATCH_TOP1", "REVIEW_TOPK", "MISMATCH_TOP5", "INVALID_IMAGE"}
        }


def prepare_text_embeddings(
    foods: list[dict],
    processor,
    model,
    torch,
    batch_size: int,
) -> tuple[list[dict], object]:
    import torch.nn.functional as functional

    features = []
    for start in range(0, len(foods), batch_size):
        batch = foods[start : start + batch_size]
        prompts = [f"This is a photo of {food['food_name']}." for food in batch]
        inputs = processor(
            text=prompts,
            padding="max_length",
            truncation=True,
            max_length=64,
            return_tensors="pt",
        )
        with torch.inference_mode():
            embeddings = model.get_text_features(**inputs)
        features.append(
            functional.normalize(embeddings.float(), dim=-1).cpu()
        )
        done = min(start + len(batch), len(foods))
        if done == len(foods) or done % (batch_size * 25) == 0:
            print(f"[LABEL] Embedding label {done}/{len(foods)}")
    return foods, torch.cat(features, dim=0)


def label_embedding_cache_path(output_dir: Path, model_id: str, foods: list[dict]) -> Path:
    labels = [
        (food["food_code"], food["food_name"])
        for food in foods
    ]
    payload = json.dumps(
        {"model_id": model_id, "labels": labels},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()[:20]
    return output_dir / "model_cache" / f"siglip2_tkpi_labels_{digest}.pt"


def detect_yolo_objects(image, detector) -> str:
    result = detector.predict(
        source=image,
        device="cpu",
        imgsz=640,
        conf=0.25,
        verbose=False,
    )[0]
    if result.boxes is None or len(result.boxes) == 0:
        return ""
    detections = []
    for class_id, confidence in zip(
        result.boxes.cls.tolist(),
        result.boxes.conf.tolist(),
    ):
        name = result.names[int(class_id)]
        label = f"{name} ({confidence:.2f})"
        if label not in detections:
            detections.append(label)
        if len(detections) == 5:
            break
    return "; ".join(detections)


def inspect_image(
    item: dict,
    food_index: dict[str, int],
    foods: list[dict],
    text_embeddings,
    processor,
    model,
    detector,
    torch,
    model_id: str,
) -> dict:
    from PIL import Image, ImageOps, UnidentifiedImageError
    import torch.nn.functional as functional

    try:
        with Image.open(item["local_path"]) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (OSError, UnidentifiedImageError) as error:
        return {
            **item,
            "audit_result": "INVALID_IMAGE",
            "model_id": model_id,
            "details": str(error)[:400],
        }

    inputs = processor(images=image, return_tensors="pt")
    with torch.inference_mode():
        image_features = model.get_image_features(**inputs)
    image_features = functional.normalize(image_features.float(), dim=-1).cpu()
    similarities = torch.mv(text_embeddings, image_features.squeeze(0))
    top_indices = torch.topk(
        similarities,
        k=min(5, len(foods)),
    ).indices.tolist()

    predicted_index = top_indices[0]
    expected_index = food_index.get(item["food_code"])
    if expected_index is None:
        expected_rank = ""
        expected_score = ""
        audit_result = "LABEL_NOT_IN_TKPI"
    else:
        expected_score_value = float(similarities[expected_index].item())
        expected_rank = int((similarities > similarities[expected_index]).sum().item()) + 1
        expected_score = f"{expected_score_value:.4f}"
        if foods[predicted_index]["food_code"] == item["food_code"]:
            audit_result = "MATCH_TOP1"
        elif expected_rank <= 5:
            audit_result = "REVIEW_TOPK"
        else:
            audit_result = "MISMATCH_TOP5"

    top_predictions = [
        (
            foods[index]["food_code"],
            foods[index]["food_name"],
            float(similarities[index].item()),
        )
        for index in top_indices
    ]
    top5 = " | ".join(
        f"{code}: {label} [{score:.4f}]"
        for code, label, score in top_predictions
    )
    return {
        **item,
        "yolo_objects": detect_yolo_objects(image, detector),
        "siglip_top1_code": foods[predicted_index]["food_code"],
        "siglip_top1_label": foods[predicted_index]["food_name"],
        "siglip_top1_similarity": f"{top_predictions[0][2]:.4f}",
        "expected_label_rank": expected_rank,
        "expected_label_similarity": expected_score,
        "siglip_top5": top5,
        "audit_result": audit_result,
        "model_id": model_id,
        "details": "Similarity is a ranking score, not a calibrated probability.",
    }


def run_audit(args: argparse.Namespace) -> None:
    if not os.path.ismount(DRIVE_MOUNT):
        raise SystemExit(
            f"Drive dataset tidak ter-mount di {DRIVE_MOUNT}; "
            "atur NUTRICARE_DRIVE_MOUNT ke mount point drive."
        )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    image_root = args.output_dir / "images"
    images = read_downloaded_images(args.manifest, image_root)
    if not images:
        raise SystemExit(
            "Tidak ada gambar berstatus downloaded/already_exists dan approved=yes. "
            "Setujui kandidat lalu unduh dahulu."
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.overwrite:
        completed = set()
    else:
        completed = completed_keys(args.output)
    pending = [image for image in images if audit_key(image) not in completed]
    if args.limit is not None:
        pending = pending[: args.limit]
    if not pending:
        print(f"Semua gambar sudah diaudit di {args.output}")
        return

    memory = available_memory_gb()
    if memory is not None:
        print(f"RAM tersedia: {memory:.2f} GiB")
        if memory < 3.0:
            print(
                "[PERINGATAN] RAM tersedia di bawah 3 GiB; tutup aplikasi berat "
                "sebelum model dimuat agar mengurangi risiko swap/OOM.",
                file=sys.stderr,
            )

    try:
        import torch
        import PIL
        from transformers import AutoModel, AutoProcessor
        from ultralytics import YOLO
    except ImportError as error:
        raise SystemExit(
            "Dependensi model lokal belum lengkap. Jalankan:\n"
            "python -m pip install -r requirements-image-audit.txt"
        ) from error

    torch.set_num_threads(min(2, os.cpu_count() or 1))
    torch.set_grad_enabled(False)
    print(f"Memuat model lokal {args.model_id} di CPU; unduhan bobot pertama kali bisa besar.")
    cache_dir = args.output_dir / "model_cache" / "huggingface"
    processor = AutoProcessor.from_pretrained(
        args.model_id,
        cache_dir=cache_dir,
    )
    model = AutoModel.from_pretrained(
        args.model_id,
        cache_dir=cache_dir,
    ).to("cpu").eval()
    detector = YOLO(args.yolo_model)
    foods = load_foods(args.dataset)
    food_index = {food["food_code"]: index for index, food in enumerate(foods)}

    embedding_cache = label_embedding_cache_path(args.output_dir, args.model_id, foods)
    if embedding_cache.exists():
        text_embeddings = torch.load(
            embedding_cache,
            map_location="cpu",
            weights_only=True,
        )
        if text_embeddings.shape[0] != len(foods):
            raise RuntimeError(f"Cache embedding tidak sesuai: {embedding_cache}")
        print(f"Menggunakan cache embedding label: {embedding_cache}")
    else:
        print(f"Menghitung embedding untuk {len(foods)} label TKPI...")
        foods, text_embeddings = prepare_text_embeddings(
            foods,
            processor,
            model,
            torch,
            args.text_batch_size,
        )
        embedding_cache.parent.mkdir(parents=True, exist_ok=True)
        torch.save(text_embeddings, embedding_cache)
        print(f"Cache embedding disimpan: {embedding_cache}")

    mode = "w" if args.overwrite or not args.output.exists() else "a"
    with args.output.open(mode, encoding="utf-8-sig" if mode == "w" else "utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=AUDIT_FIELDS)
        if mode == "w":
            writer.writeheader()
        total = len(pending)
        for number, item in enumerate(pending, start=1):
            result = inspect_image(
                item,
                food_index,
                foods,
                text_embeddings,
                processor,
                model,
                detector,
                torch,
                args.model_id,
            )
            writer.writerow(
                {field: result.get(field, "") for field in AUDIT_FIELDS}
            )
            file.flush()
            print(
                f"[{number}/{total}] {item['food_code']} {item['expected_label']}: "
                f"{result.get('audit_result')} -> "
                f"{result.get('siglip_top1_label', result.get('details', ''))}"
            )

    print(f"Selesai. Hasil audit: {args.output}")
    print("MATCH_TOP1/REVIEW_TOPK/MISMATCH_TOP5 adalah hasil ranking untuk ditinjau, bukan keputusan final.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Identifikasi gambar lokal dengan SigLIP2 dan YOLO tanpa layanan inference/API."
    )
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR / "commons_image_audit.csv",
    )
    parser.add_argument("--model-id", default=DEFAULT_MODEL)
    parser.add_argument("--yolo-model", default="yolo11n.pt")
    parser.add_argument("--text-batch-size", type=int, default=8)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--overwrite", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.text_batch_size < 1:
        raise SystemExit("--text-batch-size harus minimal 1.")
    if args.limit is not None and args.limit < 1:
        raise SystemExit("--limit harus minimal 1.")
    run_audit(args)


if __name__ == "__main__":
    main()
