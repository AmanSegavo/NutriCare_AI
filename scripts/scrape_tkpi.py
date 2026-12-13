"""Scrape TKPI dari panganku.org, versi terminal dari notebooks/01_data_scraping_TKPI.ipynb.

Cek satu makanan : python3 scripts/scrape_tkpi.py --cek KODE
Ambil semuanya   : python3 scripts/scrape_tkpi.py
"""

import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import urllib3
from bs4 import BeautifulSoup

# sertifikat situsnya bermasalah, sama seperti di notebook asli
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "sample" / "tkpi_2026_raw_baru.csv"
BASE_URL = "https://www.panganku.org/id-ID"
LIST_URL = f"{BASE_URL}/semua_nutrisi"
DETAIL_URL = f"{BASE_URL}/view"

session = requests.Session()
session.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Referer": LIST_URL,
})


def clean_nutrient_value(val):
    """'-' jadi NaN, koma desimal jadi titik."""
    val = val.strip()
    if val in ["-", "", "N/A", "null", "None"]:
        return np.nan
    val = val.replace(",", ".")
    match = re.search(r"[-+]?\d*\.\d+|\d+", val)
    return float(match.group()) if match else val


def daftar_makanan():
    res = session.get(LIST_URL, verify=False, timeout=60)
    res.raise_for_status()
    tabel = BeautifulSoup(res.text, "html.parser").find("table", {"id": "data"})
    items = []
    for row in tabel.find("tbody").find_all("tr"):
        cols = [td.get_text(strip=True) for td in row.find_all("td")]
        if len(cols) >= 5:
            items.append({"kode_pangan": cols[1], "nama_pangan": cols[2],
                          "kelompok": cols[3], "tipe": cols[4]})
    return items


def ambil_html(kode):
    res = session.post(DETAIL_URL, data={"haha": kode}, verify=False, timeout=20)
    res.raise_for_status()
    return res.text


def baris_gizi(html):
    for tabel in BeautifulSoup(html, "html.parser").find_all("table"):
        for tr in tabel.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
            cells = [c for c in cells if c != ":"]
            if len(cells) >= 2:
                yield cells[0], cells[1]


def cek(kode):
    html = ambil_html(kode)
    berkas = ROOT / f"cek_{kode}.html"
    berkas.write_text(html, encoding="utf-8")
    for nama, teks in baris_gizi(html):
        print(f"{nama[:32]:32} teks asli={teks!r:16} hasil={clean_nutrient_value(teks)}")
    print(f"\nHTML mentah disimpan di {berkas}")


def simpan(results):
    pd.DataFrame(results).to_csv(OUTPUT, index=False)


def scrape():
    items = daftar_makanan()
    print(f"Ditemukan {len(items)} makanan")
    results = pd.read_csv(OUTPUT).to_dict("records") if OUTPUT.exists() else []
    sudah = {str(r["kode_pangan"]) for r in results}
    if sudah:
        print(f"Lanjut, {len(sudah)} sudah tersimpan")
    gagal = []
    try:
        for item in items:
            kode = item["kode_pangan"]
            if kode in sudah:
                continue
            try:
                row = dict(item)
                for nama, teks in baris_gizi(ambil_html(kode)):
                    row[nama] = clean_nutrient_value(teks)
                results.append(row)
                sudah.add(kode)
                if len(results) % 100 == 0:
                    simpan(results)
                    print(f"[checkpoint] {len(results)}/{len(items)}")
                time.sleep(0.3)
            except Exception as e:
                gagal.append(kode)
                print(f"gagal {kode}: {e}")
                time.sleep(2)
    finally:
        simpan(results)  # tetap tersimpan kalau dihentikan dengan Ctrl+C
    print(f"Selesai: {len(results)}/{len(items)} di {OUTPUT}")
    if gagal:
        print(f"{len(gagal)} gagal, jalankan perintah yang sama sekali lagi")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--cek":
        cek(sys.argv[2])
    elif len(sys.argv) == 1:
        scrape()
    else:
        print(__doc__)