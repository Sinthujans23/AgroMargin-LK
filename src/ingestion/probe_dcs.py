from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]

URLS = {
    "2020_sample": (
        "https://www.statistics.gov.lk/"
        "InflationAndPrices/StaticalInformation/"
        "retail/DCSB-WRP-2020-01-W1"
    ),
    "2026_sample": (
        "https://www.statistics.gov.lk/"
        "InflationAndPrices/StaticalInformation/"
        "retail/DCSB-WRP-2026-11-W4"
    ),
    "dashboard": (
        "https://www.statistics.gov.lk/"
        "DashBoard/Prices/"
    )
}

OUTPUT = ROOT / "data/raw/dcs/probe"
OUTPUT.mkdir(parents=True, exist_ok=True)

session = requests.Session()

session.headers.update({
    "User-Agent": "Mozilla/5.0",
    "Referer": (
        "https://www.statistics.gov.lk/"
        "InflationAndPrices/StaticalInformation/"
        "RetailPrices"
    )
})

for name, url in URLS.items():

    print("\n" + "=" * 65)
    print("SOURCE:", name)
    print("=" * 65)

    try:
        response = session.get(url, timeout=60)
        response.raise_for_status()

        print("Final URL:", response.url)
        print("Status:", response.status_code)
        print("Content type:",
              response.headers.get("Content-Type"))
        print("Size:", len(response.content))

        if response.content.startswith(b"%PDF"):
            (OUTPUT / f"{name}.pdf").write_bytes(
                response.content
            )
            print("Actual PDF downloaded!")
            continue

        (OUTPUT / f"{name}.html").write_bytes(
            response.content
        )

        soup = BeautifulSoup(
            response.content, "html.parser"
        )

        if len(response.content) < 2000:
            print("\nFULL HTML:")
            print(response.text)

        print("\nEMBEDDED RESOURCES:")

        for tag in soup.find_all([
            "iframe", "embed", "object",
            "script", "a", "link"
        ]):

            for attribute in [
                "src", "href", "data"
            ]:

                value = tag.get(attribute)

                if value:
                    print(
                        tag.name,
                        attribute,
                        urljoin(response.url, value)
                    )

        print("\nINLINE SCRIPTS:")

        for script in soup.find_all("script"):

            if not script.get("src"):
                print(script.get_text()[:3000])

        print("\nTABLE COUNT:",
              len(soup.find_all("table")))

    except requests.RequestException as error:
        print("ERROR:", error)

print("\nInvestigation completed.")
print("Saved files:", OUTPUT)