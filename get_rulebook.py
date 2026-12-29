"""Download the KTU B.Tech regulations. The PDF belongs to KTU, so it is not
stored in this repository."""
import hashlib
from pathlib import Path

import requests

URL = ("http://me.cet.ac.in/downloads/26-09-2025/"
       "B.Tech%20Academic%20Regulations%20KTU%202024%20Scheme.pdf")
SHA256 = "d79a4c068692005587b203cfa11d7c01f8e2b23fcd9bcc72ea810a0fcdbeaf04"
PDF = Path(__file__).parent / "data" / "rules" / "ktu_btech_regulations_2024.pdf"

if __name__ == "__main__":
    response = requests.get(URL, timeout=60)
    response.raise_for_status()
    if hashlib.sha256(response.content).hexdigest() != SHA256:
        raise SystemExit("The file has changed since this project was built. Not saved.")
    PDF.write_bytes(response.content)
    print(f"Saved {PDF.name}")
