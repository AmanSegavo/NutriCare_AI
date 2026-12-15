"""Reconcile Wikimedia Commons search results with the TKPI food dataset."""

import argparse
import csv
import os
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "data" / "sample" / "tkpi_2026_clean.csv"
DRIVE_MOUNT = Path(os.getenv("NUTRICARE_DRIVE_MOUNT", "/mnt/nutricare-data"))
DEFAULT_OUTPUT_DIR = DRIVE_MOUNT / "BACKUP" / "Dataset Gambar Makanan"
DEFAULT_SCRAPED = DEFAULT_OUTPUT_DIR / "commons_candidates.csv"
DEFAULT_OUTPUT = DEFAULT_OUTPUT_DIR / "commons_candidates_review.xlsx"
SCRAPED_FIELDS = [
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
CANDIDATE_EXTRA_FIELDS = [
    "label_dataset",
    "kategori_dataset",
    "jenis_dataset",
    "label_match",
    "duplicate_file_on_labels",
]
CANDIDATE_HEADERS = CANDIDATE_EXTRA_FIELDS + SCRAPED_FIELDS
NO_CANDIDATE_HEADERS = [
    "food_code",
    "food_name",
    "food_category",
    "food_type",
    "scrape_status",
    "details",
]


def normalize_label(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value or "")
    return " ".join(normalized.casefold().split())


def load_csv(path: Path) -> list[dict]:
    if not path.is_file():
        raise SystemExit(f"File tidak ditemukan: {path}")
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def style_sheet(sheet, widths: dict[str, int]) -> None:
    header_fill = PatternFill("solid", fgColor="176B5B")
    for cell in sheet[1]:
        cell.fill = header_fill
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    sheet.row_dimensions[1].height = 34
    sheet.freeze_panes = "A2"
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    sheet.auto_filter.ref = sheet.dimensions


def add_table(sheet, name: str) -> None:
    if sheet.max_row < 2:
        return
    table = Table(displayName=name, ref=sheet.dimensions)
    table.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    sheet.add_table(table)


def append_spreadsheet_row(sheet, values: list) -> None:
    sheet.append(values)
    row_number = sheet.max_row
    for cell in sheet[row_number]:
        if isinstance(cell.value, str):
            cell.data_type = "s"


def make_workbook(dataset_path: Path, scraped_path: Path, output_path: Path) -> dict:
    if not os.path.ismount(DRIVE_MOUNT):
        raise SystemExit(
            f"Drive belum ter-mount di {DRIVE_MOUNT}; "
            "atur NUTRICARE_DRIVE_MOUNT ke mount point drive."
        )
    if output_path.exists():
        raise SystemExit(
            f"File review sudah ada: {output_path}. "
            "Pindahkan/ubah namanya sebelum membuat ulang agar approval tidak tertimpa."
        )

    foods = load_csv(dataset_path)
    scraped = load_csv(scraped_path)
    foods_by_code = {row["food_code"]: row for row in foods}
    rows_by_code = defaultdict(list)
    candidate_rows = [
        row for row in scraped if row.get("status") == "needs_review"
    ]
    for row in scraped:
        rows_by_code[row.get("food_code", "")].append(row)

    title_labels = defaultdict(set)
    for row in candidate_rows:
        title = row.get("commons_title", "")
        if title:
            title_labels[title].add(
                f"{row.get('food_code', '')}: {row.get('food_name', '')}"
            )

    label_mismatch_count = 0
    unmatched_code_count = 0
    candidate_sheet_rows = []
    for candidate in candidate_rows:
        food = foods_by_code.get(candidate.get("food_code", ""))
        scraped_label = candidate.get("food_name", "")
        if food is None:
            label_match = "KODE TIDAK DITEMUKAN"
            dataset_label = ""
            category = ""
            food_type = ""
            unmatched_code_count += 1
        else:
            dataset_label = food["food_name"]
            category = food.get("food_category", "")
            food_type = food.get("food_type", "")
            if normalize_label(scraped_label) == normalize_label(dataset_label):
                label_match = "COCOK"
            else:
                label_match = "LABEL BERBEDA"
                label_mismatch_count += 1

        duplicates = title_labels.get(candidate.get("commons_title", ""), set())
        duplicate_labels = "; ".join(sorted(duplicates)) if len(duplicates) > 1 else ""
        row = {
            "label_dataset": dataset_label,
            "kategori_dataset": category,
            "jenis_dataset": food_type,
            "label_match": label_match,
            "duplicate_file_on_labels": duplicate_labels,
            **candidate,
            "approved": "no",
        }
        candidate_sheet_rows.append(row)

    no_candidate_rows = []
    for food in foods:
        related = rows_by_code.get(food["food_code"], [])
        if any(row.get("status") == "needs_review" for row in related):
            continue
        status = related[0].get("status", "not_searched") if related else "not_searched"
        detail = related[0].get("details", "") if related else "Belum ada hasil scrape."
        no_candidate_rows.append(
            {
                "food_code": food["food_code"],
                "food_name": food["food_name"],
                "food_category": food.get("food_category", ""),
                "food_type": food.get("food_type", ""),
                "scrape_status": status,
                "details": detail,
            }
        )

    exact_matches = sum(row["label_match"] == "COCOK" for row in candidate_sheet_rows)
    candidate_food_codes = {
        row.get("food_code", "") for row in candidate_rows
    }
    manifest_codes = set(rows_by_code)
    all_label_mismatches = [
        row
        for row in scraped
        if row.get("food_code") in foods_by_code
        and normalize_label(row.get("food_name", ""))
        != normalize_label(foods_by_code[row["food_code"]]["food_name"])
    ]
    duplicated_titles = sum(len(labels) > 1 for labels in title_labels.values())
    status_counts = Counter(row.get("status", "") for row in scraped)
    summary = {
        "Jumlah makanan di TKPI": len(foods),
        "Jumlah baris hasil pencarian": len(scraped),
        "Kode TKPI ditemukan di manifest": len(set(foods_by_code) & manifest_codes),
        "Kode manifest tidak ditemukan di TKPI": len(manifest_codes - set(foods_by_code)),
        "Label manifest berbeda dari TKPI": len(all_label_mismatches),
        "Kode makanan dengan kandidat": len(candidate_food_codes),
        "Kandidat gambar untuk ditinjau": len(candidate_rows),
        "Makanan tanpa kandidat berlisensi pada hasil saat ini": len(no_candidate_rows),
        "Kode kandidat tidak ditemukan di TKPI": unmatched_code_count,
        "Label kandidat cocok persis": exact_matches,
        "Label kandidat berbeda": label_mismatch_count,
        "Judul file Commons muncul pada beberapa label": duplicated_titles,
        "Belum ada gambar diunduh": True,
        "Catatan status scraper": str(dict(status_counts)),
    }

    workbook = Workbook()
    overview = workbook.active
    overview.title = "Ringkasan"
    append_spreadsheet_row(overview, ["Rekonsiliasi kandidat gambar Wikimedia Commons"])
    overview["A1"].font = Font(size=16, bold=True, color="176B5B")
    append_spreadsheet_row(overview, ["Metrik", "Hasil"])
    for key, value in summary.items():
        append_spreadsheet_row(overview, [key, value])
    overview.append([])
    append_spreadsheet_row(overview, ["Cara menggunakan"])
    append_spreadsheet_row(
        overview,
        ["Tinjau sheet Kandidat Gambar, buka file_page_url, lalu ubah approved menjadi yes hanya jika foto benar."]
    )
    append_spreadsheet_row(
        overview,
        ["Downloader hanya mengambil baris berstatus needs_review dengan approved=yes."]
    )
    append_spreadsheet_row(
        overview,
        ["Status no_eligible_candidate berarti tidak ada kandidat yang lolos hasil teratas dan filter lisensi; bukan bukti Commons tidak punya gambar."]
    )
    append_spreadsheet_row(
        overview,
        ["Kandidat otomatis belum diverifikasi secara visual. Kecocokan label hanya memeriksa kode dan teks."]
    )
    overview.column_dimensions["A"].width = 75
    overview.column_dimensions["B"].width = 28
    for row in overview.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    overview.freeze_panes = "A3"

    candidates = workbook.create_sheet("Kandidat Gambar")
    append_spreadsheet_row(candidates, CANDIDATE_HEADERS)
    for row in candidate_sheet_rows:
        append_spreadsheet_row(
            candidates,
            [row.get(header, "") for header in CANDIDATE_HEADERS],
        )
    width_map = {
        "A": 34,
        "B": 32,
        "C": 24,
        "D": 20,
        "E": 48,
        "F": 15,
        "G": 42,
        "H": 14,
        "I": 52,
        "J": 28,
        "K": 38,
        "L": 34,
        "M": 86,
        "N": 58,
        "O": 14,
        "P": 32,
        "Q": 20,
        "R": 38,
        "S": 18,
        "T": 28,
    }
    style_sheet(candidates, width_map)
    add_table(candidates, "CommonsCandidates")
    approval_col = CANDIDATE_HEADERS.index("approved") + 1
    approval_letter = candidates.cell(row=1, column=approval_col).column_letter
    approval = DataValidation(
        type="list",
        formula1='"no,yes"',
        allow_blank=False,
    )
    approval.error = "Pilih no atau yes."
    approval.errorTitle = "Persetujuan tidak valid"
    approval.prompt = "Pilih yes hanya setelah memastikan foto benar dan lisensinya sesuai."
    approval.promptTitle = "Setujui unduhan"
    candidates.add_data_validation(approval)
    approval.add(f"{approval_letter}2:{approval_letter}{candidates.max_row}")
    match_col = CANDIDATE_HEADERS.index("label_match") + 1
    match_letter = candidates.cell(row=1, column=match_col).column_letter
    candidates.conditional_formatting.add(
        f"{match_letter}2:{match_letter}{candidates.max_row}",
        FormulaRule(
            formula=[f'{match_letter}2<>"COCOK"'],
            fill=PatternFill("solid", fgColor="FCE4D6"),
        ),
    )
    for row_number in range(2, candidates.max_row + 1):
        url_cell = candidates.cell(
            row=row_number,
            column=CANDIDATE_HEADERS.index("file_page_url") + 1,
        )
        if url_cell.value:
            url_cell.hyperlink = url_cell.value
            url_cell.style = "Hyperlink"

    no_candidates = workbook.create_sheet("Tanpa Kandidat")
    append_spreadsheet_row(no_candidates, NO_CANDIDATE_HEADERS)
    for row in no_candidate_rows:
        append_spreadsheet_row(
            no_candidates,
            [row.get(header, "") for header in NO_CANDIDATE_HEADERS],
        )
    style_sheet(
        no_candidates,
        {"A": 16, "B": 44, "C": 30, "D": 16, "E": 28, "F": 70},
    )
    add_table(no_candidates, "FoodsWithoutCandidates")

    workbook.properties.title = "Rekonsiliasi kandidat gambar makanan NutriCare"
    workbook.properties.subject = "Pencocokan label TKPI dan kandidat Wikimedia Commons"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output_path)
    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Cocokkan manifest Wikimedia Commons dengan label TKPI."
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--scraped", type=Path, default=DEFAULT_SCRAPED)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    summary = make_workbook(args.dataset, args.scraped, args.output)
    print(f"Review spreadsheet dibuat: {args.output}")
    for label, value in summary.items():
        print(f"{label}: {value}")


if __name__ == "__main__":
    main()
