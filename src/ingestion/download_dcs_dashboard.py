from pathlib import Path
import hashlib

import requests

ROOT = Path(__file__).resolve().parents[2]

URL = (
    "https://www.statistics.gov.lk/"
    "DashBoard/Prices/Prices_Data.php"
)

OUTPUT = ROOT / "data/raw/dcs/dashboard"
OUTPUT.mkdir(parents=True, exist_ok=True)

response = requests.get(
    URL,
    timeout=120,
    headers={
        "User-Agent": "Mozilla/5.0",
        "Referer": (
            "https://www.statistics.gov.lk/"
            "DashBoard/Prices/"
        )
    }
)

response.raise_for_status()

content = response.content
text = response.text

file_path = OUTPUT / "Prices_Data.js"
file_path.write_bytes(content)

print("=" * 65)
print("AGROMARGIN-LK - OFFICIAL DASHBOARD DATA")
print("=" * 65)

print("Source:", response.url)
print("HTTP status:", response.status_code)
print("Content type:", response.headers.get("Content-Type"))
print("Size:", len(content), "bytes")

print("\nVariable availability:")

for variable in ["prices", "pip", "uvbl"]:
    print(variable, ":", variable in text)

print("\nFirst 2500 characters:")
print(text[:2500])

print("\nLast 1000 characters:")
print(text[-1000:])

print("\nSHA256:")
print(hashlib.sha256(content).hexdigest())

print("\nSaved:", file_path)
