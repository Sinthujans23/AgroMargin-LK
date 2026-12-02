from pathlib import Path
import re
import json5
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

INPUT = (
    ROOT / "data/raw/dcs/dashboard/Prices_Data.js"
)

OUTPUT = ROOT / "data/raw/dcs/dashboard"

text = INPUT.read_text(
    encoding="utf-8-sig",
    errors="replace"
)


def extract_array(variable):

    pattern = (
        rf"\b{re.escape(variable)}\s*=\s*(\[)"
    )

    match = re.search(pattern, text)

    if not match:
        raise ValueError(
            f"Array not found: {variable}"
        )

    start = match.start(1)
    depth = 0
    quote = None
    escaped = False

    for i in range(start, len(text)):

        char = text[i]

        if quote:

            if escaped:
                escaped = False

            elif char == "\\":
                escaped = True

            elif char == quote:
                quote = None

            continue

        if char in ("'", '"'):
            quote = char

        elif char == "[":
            depth += 1

        elif char == "]":
            depth -= 1

            if depth == 0:
                return json5.loads(
                    text[start:i + 1]
                )

    raise ValueError(
        f"Incomplete array: {variable}"
    )


print("=" * 65)
print("AGROMARGIN-LK - STRUCTURED DATA EXTRACTION")
print("=" * 65)

for variable in ["prices", "pip", "uvbl"]:

    print(f"\nExtracting: {variable}")

    try:

        records = extract_array(variable)

        df = pd.DataFrame(records)

        output_file = OUTPUT / f"{variable}.csv"

        df.to_csv(
            output_file,
            index=False,
            encoding="utf-8-sig"
        )

        print("Rows:", len(df))
        print("Columns:", len(df.columns))

        print("\nColumn names:")
        print(df.columns.tolist())

        print("\nSample records:")
        print(df.iloc[:5, :8].to_string(index=False))

        if "Date" in df.columns:

            print("\nFirst reporting periods:")
            print(df["Date"].head(5).tolist())

            print("\nLatest reporting periods:")
            print(df["Date"].tail(5).tolist())

        print("\nSaved:", output_file)

    except Exception as error:
        print("EXTRACTION ERROR:", error)
