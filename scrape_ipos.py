"""
Scraper des IPOs depuis stockanalysis.com, onglet par onglet (un onglet = une année).

Parcourt chaque page /ipos/{année}/ de 2019 à 2026 et récupère pour chaque IPO :
- IPO Date
- Symbol
- Company Name
- IPO Price
- Current (prix actuel)
- Return

Les résultats sont enregistrés en CSV (un fichier par année + un fichier combiné)
dans le même dossier que ce script.
"""

import csv
import os
import time

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://stockanalysis.com/ipos/{year}/"

# Onglets ("années") à parcourir, du plus récent au plus ancien
YEARS = list(range(2026, 2018, -1))  # 2026, 2025, ..., 2019

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}

# Les résultats sont rangés dans le même dossier que ce script
LIBRARY_DIR = os.path.dirname(os.path.abspath(__file__))
COMBINED_OUTPUT_FILE = os.path.join(LIBRARY_DIR, "ipos_2019_2026.csv")

FIELDNAMES = ["Year", "IPO Date", "Symbol", "Company Name", "IPO Price", "Current", "Return"]


def fetch_page(url: str) -> str:
    response = requests.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()
    return response.text


def parse_ipos(html: str, year: int) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", id="main-table")
    if table is None:
        raise ValueError("Table des IPOs introuvable sur la page.")

    rows = table.find("tbody").find_all("tr")
    ipos = []

    for row in rows:
        cells = row.find_all("td")
        if len(cells) < 6:
            continue

        ipo_date = cells[0].get_text(strip=True)

        symbol_link = cells[1].find("a")
        symbol = symbol_link.get_text(strip=True) if symbol_link else cells[1].get_text(strip=True)

        company_name = cells[2].get_text(strip=True)
        ipo_price = cells[3].get_text(strip=True)
        current = cells[4].get_text(strip=True)
        ipo_return = cells[5].get_text(strip=True)

        ipos.append(
            {
                "Year": year,
                "IPO Date": ipo_date,
                "Symbol": symbol,
                "Company Name": company_name,
                "IPO Price": ipo_price,
                "Current": current,
                "Return": ipo_return,
            }
        )

    return ipos


def save_to_csv(ipos: list[dict], output_file: str) -> None:
    os.makedirs(os.path.dirname(output_file), exist_ok=True)

    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(ipos)


def main() -> None:
    all_ipos: list[dict] = []

    for year in YEARS:
        url = BASE_URL.format(year=year)
        print(f"Onglet {year} -> {url}")

        html = fetch_page(url)
        year_ipos = parse_ipos(html, year)

        if not year_ipos:
            print(f"  Aucune IPO trouvée pour {year}, vérifie la structure de la page.")
            continue

        # Fichier par année, dans la même bibliothèque
        year_output_file = os.path.join(LIBRARY_DIR, f"ipos_{year}.csv")
        save_to_csv(year_ipos, year_output_file)
        print(f"  {len(year_ipos)} IPOs {year} récupérées -> {year_output_file}")

        all_ipos.extend(year_ipos)

        # Pause légère entre deux requêtes pour rester correct avec le site
        time.sleep(1)

    if not all_ipos:
        print("Aucune IPO trouvée sur l'ensemble des années.")
        return

    save_to_csv(all_ipos, COMBINED_OUTPUT_FILE)

    print(f"\nTotal : {len(all_ipos)} IPOs de {min(YEARS)} à {max(YEARS)} récupérées.")
    print(f"Fichier combiné enregistré : {COMBINED_OUTPUT_FILE}")


if __name__ == "__main__":
    main()
