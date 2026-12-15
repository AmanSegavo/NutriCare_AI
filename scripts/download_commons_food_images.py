"""Find reusable food images on Wikimedia Commons and download approved results.

Search creates a CSV review manifest; it never downloads images automatically.
Set ``approved`` to ``yes`` for candidates you have checked before running the
download command.
"""

import argparse
import csv
import html
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlencode, urlparse
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "data" / "sample" / "tkpi_2026_clean.csv"
DRIVE_MOUNT = Path(os.getenv("NUTRICARE_DRIVE_MOUNT", "/mnt/nutricare-data"))
DEFAULT_OUTPUT_DIR = DRIVE_MOUNT / "BACKUP" / "Dataset Gambar Makanan"
API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = (
    "NutriCareFoodImageCollector/1.0 "
    "(https://github.com/AmanSegavo/NutriCare_AI)"
)
MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_CANDIDATES = 5
ALLOWED_DOWNLOAD_HOSTS = {"upload.wikimedia.org", "thumb.wikimedia.org"}
IMAGE_SOURCE_EXTENSIONS = {
    ".avif",
    ".bmp",
    ".gif",
    ".heic",
    ".jp2",
    ".jpeg",
    ".jpg",
    ".png",
    ".svg",
    ".tif",
    ".tiff",
    ".webp",
}
MANIFEST_FIELDS = [
    "food_code",
    "food_name",
    "search_query",
    "candidate_rank",
    "commons_title",
    "file_page_url",
    "license",
    "license_url",
    "artist",
    "attribution",
    "download_url",
    "approved",
    "local_path",
    "status",
    "details",
]


def check_drive(output_dir: Path) -> None:
    if not os.path.ismount(DRIVE_MOUNT):
        raise SystemExit(
            f"Drive belum ter-mount di {DRIVE_MOUNT}; "
            "atur NUTRICARE_DRIVE_MOUNT ke mount point drive agar data tidak "
            "masuk ke disk sistem."
        )
    output_dir.mkdir(parents=True, exist_ok=True)


def clean_metadata(value: object) -> str:
    text = html.unescape(re.sub(r"<[^>]*>", " ", str(value or "")))
    return " ".join(text.split())


def metadata_value(metadata: dict, key: str) -> str:
    item = metadata.get(key, {})
    if isinstance(item, dict):
        return clean_metadata(item.get("value", ""))
    return clean_metadata(item)


def spreadsheet_safe_row(row: dict) -> dict:
    safe_row = {}
    for key, value in row.items():
        if isinstance(value, str) and value.lstrip(" \t\r\n")[:1] in {
            "=",
            "+",
            "-",
            "@",
        }:
            value = "'" + value
        safe_row[key] = value
    return safe_row


def allowed_license(name: str) -> bool:
    normalized = " ".join(name.split()).casefold()
    if normalized in {"cc0", "public domain"}:
        return True
    return re.fullmatch(
        r"cc by(?:-sa)? (?:1\.0|2\.0|2\.5|3\.0|4\.0)",
        normalized,
    ) is not None


def is_image_file_title(title: str) -> bool:
    filename = title.partition(":")[2] or title
    return Path(unquote(filename)).suffix.casefold() in IMAGE_SOURCE_EXTENSIONS


def request_bytes(url: str, *, timeout: int = 30) -> tuple[bytes, str]:
    for attempt in range(5):
        request = Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urlopen(request, timeout=timeout) as response:
                body = response.read(MAX_IMAGE_BYTES + 1)
                if len(body) > MAX_IMAGE_BYTES:
                    raise ValueError(
                        f"Respons melebihi batas {MAX_IMAGE_BYTES // (1024 * 1024)} MB"
                    )
                return body, response.headers.get("Content-Type", "")
        except HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 4:
                raise
            retry_after = error.headers.get("Retry-After", "")
            try:
                delay = max(1.0, float(retry_after))
            except ValueError:
                delay = 2 ** attempt
        except URLError:
            if attempt == 4:
                raise
            delay = 2 ** attempt
        time.sleep(delay)
    raise RuntimeError("Permintaan gagal setelah beberapa percobaan.")


def search_commons(food_name: str) -> list[dict]:
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": food_name,
        "gsrnamespace": 6,
        "gsrlimit": MAX_CANDIDATES,
        "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata",
        "iiurlwidth": 1200,
        "format": "json",
        "formatversion": 2,
    }
    url = f"{API_URL}?{urlencode(params)}"
    body, _ = request_bytes(url)
    response = json.loads(body)
    pages = response.get("query", {}).get("pages", [])
    return sorted(pages, key=lambda page: page.get("index", 999))


def commons_page_url(title: str) -> str:
    return "https://commons.wikimedia.org/wiki/" + quote(
        title.replace(" ", "_"),
        safe=":_",
    )


def candidate_rows(food: dict, pages: list[dict]) -> list[dict]:
    rows = []
    for page in pages:
        info_list = page.get("imageinfo", [])
        if not info_list:
            continue
        info = info_list[0]
        if not (info.get("mime") or "").casefold().startswith("image/"):
            continue
        metadata = info.get("extmetadata", {})
        license_name = metadata_value(metadata, "LicenseShortName")
        license_url = metadata_value(metadata, "LicenseUrl")
        artist = metadata_value(metadata, "Artist")
        credit = metadata_value(metadata, "Credit")
        if not allowed_license(license_name):
            continue
        if license_name.casefold().startswith("cc by") and not (artist or credit):
            continue

        title = page.get("title", "")
        if not is_image_file_title(title):
            continue
        file_page = commons_page_url(title)
        download_url = info.get("thumburl") or info.get("url", "")
        if not title or not download_url:
            continue
        attribution = (
            f'"{title}" by {artist or credit or "creator not stated"}, '
            f"{license_name}"
        )
        if license_url:
            attribution += f" ({license_url})"
        attribution += (
            f"; source: {file_page}. Wikimedia thumbnail, max width 1200 px."
        )
        rows.append(
            {
                "food_code": food["food_code"],
                "food_name": food["food_name"],
                "search_query": food["food_name"],
                "candidate_rank": len(rows) + 1,
                "commons_title": title,
                "file_page_url": file_page,
                "license": license_name,
                "license_url": license_url,
                "artist": artist or credit,
                "attribution": attribution,
                "download_url": download_url,
                "approved": "",
                "local_path": "",
                "status": "needs_review",
                "details": "",
            }
        )
    return rows


def read_completed_codes(manifest: Path) -> set[str]:
    completed = set()
    if not manifest.exists():
        return completed
    with manifest.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if row.get("status") != "API_ERROR":
                completed.add(row.get("food_code", ""))
    return completed


def search_command(args: argparse.Namespace) -> None:
    check_drive(args.output_dir)
    manifest = args.manifest or args.output_dir / "commons_candidates.csv"
    manifest.parent.mkdir(parents=True, exist_ok=True)

    if args.resume and args.overwrite:
        raise SystemExit("Gunakan salah satu: --resume atau --overwrite.")
    if manifest.exists() and not (args.resume or args.overwrite):
        raise SystemExit(
            f"Manifest sudah ada: {manifest}\n"
            "Gunakan --resume untuk melanjutkan atau --overwrite untuk mengganti."
        )

    with args.dataset.open(encoding="utf-8-sig", newline="") as file:
        foods = list(csv.DictReader(file))
    if args.limit is not None:
        foods = foods[: args.limit]

    completed = read_completed_codes(manifest) if args.resume else set()
    mode = "a" if args.resume and manifest.exists() else "w"
    encoding = "utf-8" if mode == "a" else "utf-8-sig"
    searched = 0
    errors = 0
    with manifest.open(mode, encoding=encoding, newline="") as file:
        writer = csv.DictWriter(file, fieldnames=MANIFEST_FIELDS)
        if mode == "w":
            writer.writeheader()
        for food in foods:
            if food["food_code"] in completed:
                continue
            try:
                pages = search_commons(food["food_name"])
                rows = candidate_rows(food, pages)
                if not rows:
                    rows = [
                        {
                            "food_code": food["food_code"],
                            "food_name": food["food_name"],
                            "search_query": food["food_name"],
                            "candidate_rank": "",
                            "commons_title": "",
                            "file_page_url": "",
                            "license": "",
                            "license_url": "",
                            "artist": "",
                            "attribution": "",
                            "download_url": "",
                            "approved": "",
                            "local_path": "",
                            "status": "no_eligible_candidate",
                            "details": "Tidak ada hasil dengan lisensi yang diizinkan.",
                        }
                    ]
            except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as error:
                errors += 1
                rows = [
                    {
                        "food_code": food["food_code"],
                        "food_name": food["food_name"],
                        "search_query": food["food_name"],
                        "candidate_rank": "",
                        "commons_title": "",
                        "file_page_url": "",
                        "license": "",
                        "license_url": "",
                        "artist": "",
                        "attribution": "",
                        "download_url": "",
                        "approved": "",
                        "local_path": "",
                        "status": "API_ERROR",
                        "details": str(error)[:500],
                    }
                ]
                print(
                    f"[ERROR] {food['food_code']} {food['food_name']}: {error}",
                    file=sys.stderr,
                )

            writer.writerows(spreadsheet_safe_row(row) for row in rows)
            file.flush()
            searched += 1
            completed.add(food["food_code"])
            if searched % 25 == 0:
                print(f"Sudah mencari {searched} makanan; terakhir: {food['food_name']}")
            time.sleep(args.pause)

    print(f"Selesai. Item diproses: {searched}; error API: {errors}")
    print(f"Tinjau kandidat dan isi kolom approved=yes di: {manifest}")


def image_extension(url: str) -> str:
    suffix = Path(urlparse(url).path).suffix.lower()
    if suffix == ".jpeg":
        suffix = ".jpg"
    if suffix not in {".jpg", ".png", ".webp", ".gif"}:
        raise ValueError(f"Format thumbnail tidak didukung: {suffix or 'tidak diketahui'}")
    return suffix


def download_command(args: argparse.Namespace) -> None:
    check_drive(args.output_dir)
    manifest = args.manifest or (
        args.output_dir / "commons_candidates_review.xlsx"
        if (args.output_dir / "commons_candidates_review.xlsx").exists()
        else args.output_dir / "commons_candidates.csv"
    )
    if not manifest.exists():
        raise SystemExit(f"Manifest tidak ditemukan: {manifest}")

    image_dir = args.output_dir / "images"
    image_dir.mkdir(parents=True, exist_ok=True)
    rows, manifest_info = read_download_manifest(manifest)

    approved = [
        row
        for row in rows
        if str(row.get("approved") or "").strip().casefold()
        in {"yes", "y", "true", "1"}
        and row.get("status") in {"needs_review", "DOWNLOAD_ERROR"}
    ]
    if not approved:
        print("Belum ada kandidat berstatus needs_review dengan approved=yes.")
        return

    downloaded = 0
    for row in approved:
        try:
            parsed_url = urlparse(row["download_url"])
            if parsed_url.hostname not in ALLOWED_DOWNLOAD_HOSTS:
                raise ValueError(
                    f"Host URL tidak diizinkan: {parsed_url.hostname or 'kosong'}."
                )
            if not allowed_license(row["license"]):
                raise ValueError("Lisensi tidak termasuk daftar yang diizinkan.")
            if not is_image_file_title(row["commons_title"]):
                raise ValueError(
                    "File Commons sumber bukan format gambar yang didukung."
                )
            suffix = image_extension(row["download_url"])
            filename = (
                f"{row['food_code']}_{int(row['candidate_rank']):02d}{suffix}"
            )
            target = image_dir / filename
            if target.exists():
                row["status"] = "already_exists"
                row["local_path"] = str(target)
                continue
            body, content_type = request_bytes(row["download_url"])
            if not content_type.lower().startswith("image/"):
                raise ValueError(f"Content-Type bukan gambar: {content_type}")
            target.write_bytes(body)
            row["status"] = "downloaded"
            row["local_path"] = str(target)
            downloaded += 1
            print(f"[OK] {row['food_code']} {row['food_name']} -> {target.name}")
        except (HTTPError, URLError, TimeoutError, ValueError) as error:
            row["status"] = "DOWNLOAD_ERROR"
            row["details"] = str(error)[:500]
            print(f"[ERROR] {row['food_code']}: {error}", file=sys.stderr)
        time.sleep(args.pause)

    write_download_manifest(manifest, rows, manifest_info)
    print(f"Unduhan selesai: {downloaded} gambar baru; metadata diperbarui di {manifest}")


def read_download_manifest(manifest: Path) -> tuple[list[dict], dict]:
    if manifest.suffix.casefold() == ".xlsx":
        try:
            from openpyxl import load_workbook
        except ImportError as error:
            raise SystemExit(
                "Membaca persetujuan .xlsx memerlukan openpyxl. "
                "Pasang dependensi proyek dengan: pip install -r requirements.txt"
            ) from error

        workbook = load_workbook(manifest)
        if "Kandidat Gambar" not in workbook.sheetnames:
            raise SystemExit("Sheet 'Kandidat Gambar' tidak ditemukan di spreadsheet.")
        worksheet = workbook["Kandidat Gambar"]
        headers = [cell.value for cell in worksheet[1]]
        columns = {
            str(header): index + 1
            for index, header in enumerate(headers)
            if header is not None
        }
        missing_fields = set(MANIFEST_FIELDS) - set(columns)
        if missing_fields:
            raise SystemExit(
                f"Kolom wajib tidak ditemukan di spreadsheet: {sorted(missing_fields)}"
            )

        rows = []
        row_numbers = []
        for row_number in range(2, worksheet.max_row + 1):
            row = {
                field: worksheet.cell(row_number, columns[field]).value
                for field in MANIFEST_FIELDS
            }
            if not row.get("food_code"):
                continue
            rows.append(row)
            row_numbers.append(row_number)
        return rows, {
            "kind": "xlsx",
            "workbook": workbook,
            "worksheet": worksheet,
            "columns": columns,
            "row_numbers": row_numbers,
        }

    with manifest.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != MANIFEST_FIELDS:
            raise SystemExit("Kolom manifest CSV tidak sesuai; tidak ada gambar yang diunduh.")
        return list(reader), {"kind": "csv"}


def write_download_manifest(manifest: Path, rows: list[dict], info: dict) -> None:
    if info["kind"] == "xlsx":
        worksheet = info["worksheet"]
        for row, row_number in zip(rows, info["row_numbers"]):
            for field in ("status", "local_path", "details"):
                worksheet.cell(
                    row=row_number,
                    column=info["columns"][field],
                    value=row.get(field, ""),
                )
        info["workbook"].save(manifest)
        return

    temp_manifest = manifest.with_suffix(manifest.suffix + ".tmp")
    with temp_manifest.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(
            {field: row.get(field, "") for field in MANIFEST_FIELDS}
            for row in rows
        )
    temp_manifest.replace(manifest)


def approve_all_command(args: argparse.Namespace) -> None:
    check_drive(args.output_dir)
    manifest = args.manifest or args.output_dir / "commons_candidates_review.xlsx"
    if not manifest.exists():
        raise SystemExit(f"Review spreadsheet tidak ditemukan: {manifest}")
    if manifest.suffix.casefold() != ".xlsx":
        raise SystemExit("Persetujuan massal hanya didukung untuk file .xlsx.")
    if not args.confirm:
        raise SystemExit(
            "Untuk menandai kandidat berlabel cocok agar diunduh, tambahkan --confirm."
        )

    rows, info = read_download_manifest(manifest)
    columns = info["columns"]
    if "label_match" not in columns:
        raise SystemExit("Kolom label_match tidak ditemukan di sheet Kandidat Gambar.")

    approved_count = 0
    excluded_count = 0
    worksheet = info["worksheet"]
    for row, row_number in zip(rows, info["row_numbers"]):
        label_match = worksheet.cell(
            row=row_number,
            column=columns["label_match"],
        ).value
        if row.get("status") not in {"needs_review", "DOWNLOAD_ERROR"}:
            continue
        eligible = (
            allowed_license(str(row.get("license") or ""))
            and is_image_file_title(str(row.get("commons_title") or ""))
            and str(label_match or "").strip().upper() == "COCOK"
        )
        worksheet.cell(
            row=row_number,
            column=columns["approved"],
            value="yes" if eligible else "no",
        )
        if eligible:
            approved_count += 1
        else:
            excluded_count += 1

    info["workbook"].save(manifest)
    print(
        f"Ditandai untuk diunduh: {approved_count}; "
        f"baris non-gambar/tidak cocok dikecualikan: {excluded_count}. "
        "Ini bukan validasi visual; foto akan tetap perlu diperiksa model lokal."
    )
    print(f"Spreadsheet diperbarui: {manifest}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Cari kandidat gambar berlisensi di Wikimedia Commons."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    search = subparsers.add_parser(
        "search",
        help="Cari kandidat dan buat manifest untuk ditinjau; tidak mengunduh gambar.",
    )
    search.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    search.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    search.add_argument("--manifest", type=Path)
    search.add_argument("--limit", type=int)
    search.add_argument("--pause", type=float, default=1.0)
    search.add_argument("--resume", action="store_true")
    search.add_argument("--overwrite", action="store_true")
    search.set_defaults(func=search_command)

    download = subparsers.add_parser(
        "download",
        help="Unduh hanya baris yang sudah disetujui di manifest.",
    )
    download.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    download.add_argument("--manifest", type=Path)
    download.add_argument("--pause", type=float, default=1.0)
    download.set_defaults(func=download_command)

    approve_all = subparsers.add_parser(
        "approve-all",
        help="Tandai semua kandidat berlisensi dengan label yang cocok untuk diunduh.",
    )
    approve_all.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    approve_all.add_argument("--manifest", type=Path)
    approve_all.add_argument("--confirm", action="store_true")
    approve_all.set_defaults(func=approve_all_command)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if getattr(args, "pause", 1.0) < 1.0:
        raise SystemExit("--pause minimal 1 detik untuk menghormati layanan Commons.")
    args.func(args)


if __name__ == "__main__":
    main()
