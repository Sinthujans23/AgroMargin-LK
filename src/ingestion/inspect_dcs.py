from pathlib import Path
from io import BytesIO
import time

import pandas as pd
import requests
import pdfplumber
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]

MANIFEST = ROOT / "data/raw/dcs/report_manifest.csv"
OUTPUT = ROOT / "data/raw/dcs/samples"

OUTPUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(MANIFEST)

samples = pd.concat([
    df.groupby("year").head(1),
    df.groupby("year").tail(1)
]).drop_duplicates("source_url")

session = requests.Session()
session.headers.update({
    "User-Agent": "AgroMargin-LK Academic Research"
})

results = []

print("=" * 65)
print("AGROMARGIN-LK - DATA FORMAT INSPECTION")
print("=" * 65)

for row in samples.itertuples(index=False):

    name = (
        f"{row.year}-{row.month:02d}"
        f"-W{row.week_of_month}"
    )

    print(f"\nInspecting: {name}")

    try:
        response = session.get(
            row.source_url,
            timeout=60
        )
        response.raise_for_status()

        content = response.content
        content_type = response.headers.get(
            "Content-Type", ""
        )

        print("HTTP status:", response.status_code)
        print("Content type:", content_type)
        print("File size:", len(content), "bytes")

        if content.startswith(b"%PDF"):

            file_path = OUTPUT / f"{name}.pdf"
            file_path.write_bytes(content)

            with pdfplumber.open(BytesIO(content)) as pdf:

                print("PDF pages:", len(pdf.pages))

                text = "\n".join(
                    page.extract_text() or ""
                    for page in pdf.pages
                )

                (OUTPUT / f"{name}.txt").write_text(
                    text, encoding="utf-8"
                )

                table_count = 0

                for page_no, page in enumerate(
                    pdf.pages, start=1
                ):
                    tables = page.extract_tables()

                    for table_no, table in enumerate(
                        tables, start=1
                    ):
                        table_count += 1

                        pd.DataFrame(table).to_csv(
                            OUTPUT / (
                                f"{name}_page{page_no}"
                                f"_table{table_no}.csv"
                            ),
                            index=False,
                            header=False
                        )

                print("Extracted tables:", table_count)
                print("Text preview:")
                print(text[:1500])

                results.append({
                    "period": name,
                    "format": "PDF",
                    "pages": len(pdf.pages),
                    "tables": table_count,
                    "text_length": len(text),
                    "status": "success",
                    "source_url": row.source_url
                })

        elif content.startswith(b"PK\x03\x04"):

            file_path = OUTPUT / f"{name}.xlsx"
            file_path.write_bytes(content)

            sheets = pd.read_excel(
                BytesIO(content),
                sheet_name=None
            )

            for i, (sheet, table) in enumerate(
                sheets.items(), start=1
            ):
                table.to_csv(
                    OUTPUT / f"{name}_sheet{i}.csv",
                    index=False
                )

                print("Sheet:", sheet)
                print("Shape:", table.shape)
                print(table.head())

            results.append({
                "period": name,
                "format": "Excel",
                "status": "success",
                "source_url": row.source_url
            })

        else:

            soup = BeautifulSoup(
                content, "html.parser"
            )

            (OUTPUT / f"{name}.html").write_bytes(
                content
            )

            tables = soup.find_all("table")

            print("HTML tables:", len(tables))
            print("Page preview:")
            print(soup.get_text(" ", strip=True)[:1500])

            for link in soup.find_all("a", href=True):
                href = link["href"]

                if any(
                    ext in href.lower()
                    for ext in [".pdf", ".xlsx", ".csv"]
                ):
                    print("Download link:", href)

            results.append({
                "period": name,
                "format": "HTML or other",
                "tables": len(tables),
                "status": "needs_inspection",
                "source_url": row.source_url
            })

    except Exception as error:

        print("ERROR:", error)

        results.append({
            "period": name,
            "status": "failed",
            "error": str(error),
            "source_url": row.source_url
        })

    time.sleep(1)

report = pd.DataFrame(results)

report.to_csv(
    OUTPUT / "inspection_summary.csv",
    index=False
)

print("\n" + "=" * 65)
print("INSPECTION SUMMARY")
print("=" * 65)

print(report.to_string(index=False))
print("\nSaved to:", OUTPUT)
