"""
Check: what share of ALL reports for each GLP-1 are serious?
We ask openFDA to count for us, so this uses every report, not just our sample.
Run:  python check_serious.py
"""
import requests

with open("my_key.txt") as f:
    KEY = f.read().strip()

URL = "https://api.fda.gov/drug/event.json"

for drug in ["semaglutide", "tirzepatide", "liraglutide", "dulaglutide"]:
    params = {
        "api_key": KEY,
        # all reports from 2019 to 2025 for this drug
        "search": f'patient.drug.openfda.generic_name:"{drug}"'
                  ' AND receivedate:[20190101 TO 20251231]',
        "count": "serious",          # FDA counts serious (1) vs not serious (2)
    }
    results = requests.get(URL, params=params, timeout=60).json()["results"]
    counts = {r["term"]: r["count"] for r in results}
    serious, not_serious = counts.get(1, 0), counts.get(2, 0)
    pct = 100 * serious / (serious + not_serious)
    print(f"{drug:12s}  all reports: {serious + not_serious:>7,}   serious: {pct:.1f}%")