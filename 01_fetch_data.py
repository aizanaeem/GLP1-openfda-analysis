"""
Step 1 of the project: download GLP-1 side-effect reports from openFDA.

How to run:  python 01_fetch_data.py
It saves one file per drug per month in the raw folder.
If it stops halfway, run it again. It skips files it already has.

Version 2: fair (random) sample.
    Version 1 took the FIRST 100 reports of each month. A check against
    FDA's exact counts (check_serious.py) showed that sample was lopsided
    (semaglutide looked 86.6% serious in our sample, but it is 51.0% overall).
    Now we take 5 groups of 20 reports from RANDOM spots in each month.
"""
import os
import json
import time
import random
import calendar
import requests

# read the secret key from my_key.txt (this file never goes to GitHub)
with open("my_key.txt") as f:
    KEY = f.read().strip()

URL = "https://api.fda.gov/drug/event.json"
DRUGS = ["semaglutide", "tirzepatide", "liraglutide", "dulaglutide"]
YEARS = range(2019, 2026)   # 2019 to 2025
PER_MONTH = 100             # how many reports we want each month
GROUP = 20                  # we take them in groups of 20...
GROUPS = PER_MONTH // GROUP  # ...so 5 groups per month
MAX_SKIP = 25000            # openFDA will not skip further than this

os.makedirs("raw", exist_ok=True)


def ask_fda(params):
    """Ask openFDA one time and give back the answer.
    If FDA's server has a hiccup (error 500+) or the internet is slow
    (timeout), wait and try again, up to 5 times."""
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
        if r.status_code == 404:              # 404 here means "no reports found"
            return {"meta": {"results": {"total": 0}}, "results": []}
        if r.status_code == 429:              # we asked too fast, so wait and try again
            print("too fast, waiting 60 seconds...")
            time.sleep(60)
            continue
        if r.status_code >= 500:              # FDA server hiccup, not our fault
            tries += 1
            if tries > 5:                     # still broken after 5 tries: skip this one
                print("  FDA server error 5 times, skipping one group")
                return {"meta": {"results": {"total": 0}}, "results": []}
            print(f"  FDA server error {r.status_code}, trying again in 10 seconds...")
            time.sleep(10)
            continue
        r.raise_for_status()                  # stop if something else went wrong
        time.sleep(0.3)                       # small rest between asks
        return r.json()


def save(data, path):
    """Save an answer in a file so we never ask again."""
    with open(path, "w") as f:
        json.dump(data, f)


for drug in DRUGS:
    # 1) the exact number of reports per day, for the whole history (one ask)
    path = f"raw/{drug}_daily_counts.json"
    if not os.path.exists(path):
        save(ask_fda({"search": f'patient.drug.openfda.generic_name:"{drug}"',
                      "count": "receivedate"}), path)

    # 2) a fair sample of real reports, month by month
    for year in YEARS:
        for month in range(1, 13):
            path = f"raw/{drug}_{year}_{month:02d}.json"
            if os.path.exists(path):          # already have this month, skip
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

print("All done! Write today's date in your worklog as the pull date.")