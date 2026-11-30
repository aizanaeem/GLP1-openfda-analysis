"""
Step 1: Download GLP-1 side effect reports from the openFDA website.
To run this file: python 01_fetch_data.py
The code downloads reports for each drug and month and saves them
in the raw folder.
If the code stops before finishing, just run it again. It will skip
the files that have already been downloaded.
Version 2: Random sampling
In Version 1, we downloaded the first 100 reports from each month.
After checking the results with the FDA's actual counts using
check_serious.py, we noticed that our sample was not balanced.
For example, semaglutide showed 86.6% serious reports in our sample,
while the actual percentage was 51%.
To improve this, we changed the sampling method. Now we randomly
pick 5 groups of 20 reports from different spots in each month.
This should give us a more balanced sample.
"""

import os
import json
import time
import random
import calendar
import requests

# read the secret key from my_key.txt 
with open("my_key.txt") as f:
    KEY = f.read().strip()

URL = "https://api.fda.gov/drug/event.json"
DRUGS = ["semaglutide", "tirzepatide", "liraglutide", "dulaglutide"]
YEARS = range(2019, 2026)   # 2019 to 2025
PER_MONTH = 100             # we want 100 reports each month
GROUP = 20                  # we take them in groups of 20
GROUPS = PER_MONTH // GROUP  # so 5 groups per month
MAX_SKIP = 25000            # openFDA will not skip further than this

os.makedirs("raw", exist_ok=True)


def ask_fda(params):
    """Send a request to openFDA and get the response.
If the FDA server has an error (500 or higher) or the internet
connection is slow and the request times out, wait a little and
try again. It will try up to 5 times before stopping.
"""

    params = dict(params, api_key=KEY)
    tries = 0
    while True:
        try:
            r = requests.get(URL, params=params, timeout=60)
        except requests.exceptions.RequestException as e:   # timeout or no connection
            tries += 1
            if tries > 5:
                print("  could not reach FDA 5 times, skipping one group")
                return {"meta": {"results": {"total": 0}}, "results": []}
            print(f"  connection problem ({type(e).__name__}), trying again in 20 seconds...")
            time.sleep(20)
            continue
        if r.status_code == 404:              # 404 means "no reports found"
            return {"meta": {"results": {"total": 0}}, "results": []}
        if r.status_code == 429:              
            print("too fast, waiting 60 seconds...")
            time.sleep(60)
            continue
        if r.status_code >= 500:              
            tries += 1
            if tries > 5:                     # still broken after 5 tries: skip this one
                print("  FDA server error 5 times, skipping one group")
                return {"meta": {"results": {"total": 0}}, "results": []}
            print(f"  FDA server error {r.status_code}, trying again in 10 seconds...")
            time.sleep(10)
            continue
        r.raise_for_status()                  # stop if something else went wrong
        time.sleep(0.3)                       
        return r.json()


def save(data, path):
    """Saving an answer in a file so we never ask again."""
    with open(path, "w") as f:
        json.dump(data, f)


for drug in DRUGS:
    # 1) the exact number of reports per day, for the whole history
    path = f"raw/{drug}_daily_counts.json"
    if not os.path.exists(path):
        save(ask_fda({"search": f'patient.drug.openfda.generic_name:"{drug}"',
                      "count": "receivedate"}), path)

    # 2) a fair sample of real reports, month by month
    for year in YEARS:
        for month in range(1, 13):
            path = f"raw/{drug}_{year}_{month:02d}.json"
            if os.path.exists(path):          # skip if we already have this month
                continue

            last_day = calendar.monthrange(year, month)[1]
            dates = f"[{year}{month:02d}01 TO {year}{month:02d}{last_day}]"
            search = (f'patient.drug.openfda.generic_name:"{drug}"'
                      f' AND receivedate:{dates}')

            # first ask: how many reports are there this month in total?
            total = ask_fda({"search": search, "limit": 1})["meta"]["results"]["total"]

            if total <= PER_MONTH:
                # small month: just take all of them
                results = ask_fda({"search": search, "limit": PER_MONTH})["results"] if total else []
            else:
                # big month: pick 5 random starting spots, take 20 from each
                last_start = min(total, MAX_SKIP) - GROUP
                # same "random" picks every time for this drug + month, even after a restart
                picker = random.Random(f"503-{drug}-{year}-{month}")
                starts = picker.sample(range(0, last_start + 1), k=GROUPS)
                results = []
                for s in starts:
                    results += ask_fda({"search": search, "limit": GROUP, "skip": s})["results"]

            save({"meta": {"total_in_month": total, "sampled": len(results)},
                  "results": results}, path)
        print("finished", drug, year)

print("All done")