"""
Step 1 of the project: download GLP-1 side-effect reports from openFDA.

How to run:  python 01_fetch_data.py
It saves one file per drug per month in the raw folder.
If it stops halfway, run it again. It skips files it already has.
"""
import os
import json
import time
import calendar
import requests

# read the secret key from my_key.txt (this file never goes to GitHub)
with open("my_key.txt") as f:
    KEY = f.read().strip()

URL = "https://api.fda.gov/drug/event.json"
DRUGS = ["semaglutide", "tirzepatide", "liraglutide", "dulaglutide"]
YEARS = range(2019, 2026)   # 2019 to 2025
PER_MONTH = 100             # how many reports we take each month

os.makedirs("raw", exist_ok=True)   # make the raw folder if it is not there


def ask_fda(params, path):
    """Ask openFDA one time and save the answer in a file."""
    if os.path.exists(path):          # we already have this file, so skip
        return
    params["api_key"] = KEY
    r = requests.get(URL, params=params, timeout=60)

    if r.status_code == 404:          # 404 here means "no reports found"
        data = {"results": []}
    elif r.status_code == 429:        # we asked too fast, so wait and try again
        print("too fast, waiting 60 seconds...")
        time.sleep(60)
        return ask_fda(params, path)
    else:
        r.raise_for_status()          # stop if something else went wrong
        data = r.json()

    with open(path, "w") as f:        # save it so we never ask again
        json.dump(data, f)
    time.sleep(0.5)                   # small rest between asks


for drug in DRUGS:
    # 1) the exact number of reports per day, for the whole history (one ask)
    ask_fda({"search": f'patient.drug.openfda.generic_name:"{drug}"',
             "count": "receivedate"},
            f"raw/{drug}_daily_counts.json")

    # 2) a sample of real reports, month by month
    for year in YEARS:
        for month in range(1, 13):
            last_day = calendar.monthrange(year, month)[1]
            dates = f"[{year}{month:02d}01 TO {year}{month:02d}{last_day}]"
            search = (f'patient.drug.openfda.generic_name:"{drug}"'
                      f' AND receivedate:{dates}')
            ask_fda({"search": search, "limit": PER_MONTH},
                    f"raw/{drug}_{year}_{month:02d}.json")
        print("finished", drug, year)

print("All done! Write today's date in your worklog as the pull date.")