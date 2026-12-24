"""
Scraper des profils d'entreprises IPO depuis stockanalysis.com, année par année.

Étapes, pour chaque année (2019 à 2026) :
1. Va sur https://stockanalysis.com/ipos/{année}/
2. Pour chaque IPO dont le "Symbol" est cliquable (lien vers sa fiche),
   ouvre l'onglet "Company" (profil) de cette fiche :
   https://stockanalysis.com/stocks/{symbol}/company/
3. Récupère, dans l'encadré profil :
   - Country
   - Founded
   - IPO Date
   - Industry
   - Sector
   - CEO

Le résultat est enregistré en CSV (un fichier par année) dans le même dossier
que ce script, comme pour le premier.
"""

import csv
import os
import time

import requests
from bs4 import BeautifulSoup

IPO_LIST_URL = "https://stockanalysis.com/ipos/{year}/"
COMPANY_PAGE_URL = "https://stockanalysis.com/stocks/{symbol}/company/"

# Années à parcourir, de la plus récente à la plus ancienne
YEARS = list(range(2026, 2018, -1))  # 2026, 2025, ..., 2019

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}

# Même dossier que ce script, comme pour le premier
LIBRARY_DIR = os.path.dirname(os.path.abspath(__file__))

PROFILE_FIELDS = ["Country", "Founded", "IPO Date", "Industry", "Sector", "CEO"]
FIELDNAMES = ["Symbol", "Company Name"] + PROFILE_FIELDS

# Pause entre deux requêtes pour rester correct avec le site
REQUEST_DELAY_SECONDS = 1.5
MAX_RETRIES = 5


def fetch_page(url: str) -> str:
    session = requests.Session()
    for attempt in range(1, MAX_RETRIES + 1):
        response = session.get(url, headers=HEADERS, timeout=15)

        if response.status_code == 429:
            # Trop de requêtes : on respecte Retry-After s'il est fourni,
            # sinon on augmente l'attente à chaque tentative.
            wait = float(response.headers.get("Retry-After", 0)) or attempt * 5
            print(f"    429 reçu, pause de {wait:.0f}s avant nouvelle tentative ({attempt}/{MAX_RETRIES})")
            time.sleep(wait)
            continue

        response.raise_for_status()
        return response.text

    raise requests.HTTPError(f"Toujours limité (429) après {MAX_RETRIES} tentatives : {url}")


def get_clickable_ipos(html: str) -> list[dict]:
    """Récupère, pour la page /ipos/2026/, les lignes dont le Symbol est cliquable."""
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", id="main-table")
    if table is None:
        raise ValueError("Table des IPOs introuvable sur la page.")

    ipos = []
    for row in table.find("tbody").find_all("tr"):
        cells = row.find_all("td")
        if len(cells) < 6:
            continue

        symbol_link = cells[1].find("a")
        if symbol_link is None:
            # Symbol non cliquable -> pas de fiche entreprise à scraper
            continue

        symbol = symbol_link.get_text(strip=True)
        company_name = cells[2].get_text(strip=True)
        ipos.append({"Symbol": symbol, "Company Name": company_name})

    return ipos


def parse_profile(html: str) -> dict:
    """Récupère les infos Country / Founded / IPO Date / Industry / Sector / CEO."""
    soup = BeautifulSoup(html, "html.parser")

    profile = {}
    for table in soup.find_all("table"):
        first_row = table.find("tr")
        if first_row is None:
            continue
        first_cell = first_row.find("td")
        if first_cell is None:
            continue

        if first_cell.get_text(strip=True) != "Country":
            continue

        # C'est la bonne table : on lit toutes ses lignes label -> valeur
        for row in table.find_all("tr"):
            cells = row.find_all("td")
            if len(cells) != 2:
                continue
            label = cells[0].get_text(strip=True)
            value = cells[1].get_text(strip=True)
            profile[label] = value
        break

    return profile


def load_existing_results(output_file: str) -> dict:
    """Relit un CSV déjà généré pour ne pas re-scraper les profils déjà obtenus."""
    if not os.path.exists(output_file):
        return {}

    existing = {}
    with open(output_file, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            existing[row["Symbol"]] = row
    return existing


def scrape_year_profiles(year: int) -> None:
    output_file = os.path.join(LIBRARY_DIR, f"ipos_{year}_profiles.csv")
    list_url = IPO_LIST_URL.format(year=year)

    print(f"\n=== Année {year} -> {list_url} ===")
    ipo_list_html = fetch_page(list_url)
    ipos = get_clickable_ipos(ipo_list_html)
    print(f"{len(ipos)} IPOs {year} avec un symbole cliquable trouvées.")

    existing_results = load_existing_results(output_file)

    results = []
    for i, ipo in enumerate(ipos, start=1):
        symbol = ipo["Symbol"]

        # Si on a déjà un profil complet pour ce symbole (run précédent), on le garde tel quel.
        cached = existing_results.get(symbol)
        if cached and cached.get("Country") and cached.get("CEO"):
            print(f"[{i}/{len(ipos)}] {symbol} -> déjà récupéré, on garde le profil existant")
            results.append(cached)
            continue

        url = COMPANY_PAGE_URL.format(symbol=symbol.lower())
        print(f"[{i}/{len(ipos)}] {symbol} -> {url}")

        try:
            html = fetch_page(url)
            profile = parse_profile(html)
        except requests.RequestException as exc:
            print(f"  Erreur sur {symbol} : {exc}")
            profile = {}

        row = {"Symbol": symbol, "Company Name": ipo["Company Name"]}
        for field in PROFILE_FIELDS:
            row[field] = profile.get(field, "")

        results.append(row)
        time.sleep(REQUEST_DELAY_SECONDS)

    os.makedirs(LIBRARY_DIR, exist_ok=True)
    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(results)

    missing = [r["Symbol"] for r in results if not r.get("Country") and not r.get("CEO")]
    print(f"{len(results)} profils dans le fichier ({len(results) - len(missing)} complets, {len(missing)} toujours vides).")
    if missing:
        print(f"Profils encore vides pour {year} : {missing}")
    print(f"Fichier enregistré : {output_file}")


def main() -> None:
    for year in YEARS:
        scrape_year_profiles(year)

    print("\nToutes les années ont été traitées.")


if __name__ == "__main__":
    main()
