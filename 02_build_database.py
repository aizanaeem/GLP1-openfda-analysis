"""
Step 2 of the project: turn the messy JSON files into a clean SQLite database (3NF).

How to run:  python 02_build_database.py
It makes:    glp1.db

The big idea:
    One raw report = one patient + a LIST of drugs + a LIST of reactions,
    plus codes like "1" or "801" that mean nothing on their own.
    We split it into small tables so nothing is repeated,
    and we keep the meaning of every code in its own lookup table.
"""
import os
import json
import glob
import sqlite3

DB = "glp1.db"
GLP1 = ["SEMAGLUTIDE", "TIRZEPATIDE", "LIRAGLUTIDE", "DULAGLUTIDE"]

if os.path.exists(DB):                  # start fresh every time we run this
    os.remove(DB)
con = sqlite3.connect(DB)
cur = con.cursor()
cur.execute("PRAGMA foreign_keys = ON")  # make SQLite check that links are real

# ---------------------------------------------------------------
# 1. MAKE THE TABLES
# ---------------------------------------------------------------
cur.executescript("""
-- lookup tables: one row per code, so each label is saved only once
CREATE TABLE reporter_types (reporter_type_id INTEGER PRIMARY KEY, label TEXT NOT NULL);
CREATE TABLE sexes          (sex_id           INTEGER PRIMARY KEY, label TEXT NOT NULL);
CREATE TABLE outcomes       (outcome_id       INTEGER PRIMARY KEY, label TEXT NOT NULL);
CREATE TABLE drug_roles     (role_id          INTEGER PRIMARY KEY, label TEXT NOT NULL);

-- one row per report
CREATE TABLE reports (
    report_id        TEXT PRIMARY KEY,
    receive_date     TEXT NOT NULL,           -- YYYY-MM-DD
    serious          INTEGER NOT NULL,        -- 1 = yes, 0 = no
    hospitalized     INTEGER NOT NULL,
    died             INTEGER NOT NULL,
    reporter_type_id INTEGER REFERENCES reporter_types(reporter_type_id),
    country          TEXT,
    sample_weight    REAL NOT NULL            -- how many real reports this one "speaks for"
);

-- one row per report (the patient in that report)
CREATE TABLE patients (
    report_id TEXT PRIMARY KEY REFERENCES reports(report_id),
    age_years REAL,
    sex_id    INTEGER REFERENCES sexes(sex_id)
);

-- one row per drug name
CREATE TABLE drugs (
    drug_id         INTEGER PRIMARY KEY,
    generic_name    TEXT UNIQUE NOT NULL,
    glp1_ingredient TEXT                      -- e.g. SEMAGLUTIDE, or NULL if not a GLP-1
);

-- one row per company
CREATE TABLE manufacturers (
    manufacturer_id INTEGER PRIMARY KEY,
    name            TEXT UNIQUE NOT NULL
);

-- which company makes which drug (many to many)
CREATE TABLE drug_manufacturers (
    drug_id         INTEGER REFERENCES drugs(drug_id),
    manufacturer_id INTEGER REFERENCES manufacturers(manufacturer_id),
    PRIMARY KEY (drug_id, manufacturer_id)
);

-- which drugs are in which report (many to many)
CREATE TABLE report_drugs (
    report_id    TEXT    REFERENCES reports(report_id),
    drug_id      INTEGER REFERENCES drugs(drug_id),
    role_id      INTEGER REFERENCES drug_roles(role_id),
    product_name TEXT,                        -- name as the reporter typed it, e.g. OZEMPIC
    indication   TEXT,                        -- why the patient took it
    PRIMARY KEY (report_id, drug_id, role_id)
);

-- one row per reaction name
CREATE TABLE reactions (
    reaction_id INTEGER PRIMARY KEY,
    term        TEXT UNIQUE NOT NULL
);

-- which reactions are in which report (many to many)
CREATE TABLE report_reactions (
    report_id   TEXT    REFERENCES reports(report_id),
    reaction_id INTEGER REFERENCES reactions(reaction_id),
    outcome_id  INTEGER REFERENCES outcomes(outcome_id),
    PRIMARY KEY (report_id, reaction_id)
);

-- exact number of reports per drug per day (from the "count" files)
CREATE TABLE daily_counts (
    drug_id      INTEGER REFERENCES drugs(drug_id),
    receive_date TEXT,
    n_reports    INTEGER,
    PRIMARY KEY (drug_id, receive_date)
);
""")

# ---------------------------------------------------------------
# 2. FILL THE LOOKUP TABLES (meanings come from the openFDA docs)
# ---------------------------------------------------------------
cur.executemany("INSERT INTO reporter_types VALUES (?, ?)", [
    (1, "Physician"), (2, "Pharmacist"), (3, "Other health professional"),
    (4, "Lawyer"), (5, "Consumer")])
cur.executemany("INSERT INTO sexes VALUES (?, ?)", [
    (0, "Unknown"), (1, "Male"), (2, "Female")])
cur.executemany("INSERT INTO outcomes VALUES (?, ?)", [
    (1, "Recovered"), (2, "Recovering"), (3, "Not recovered"),
    (4, "Recovered with lasting effects"), (5, "Fatal"), (6, "Unknown")])
cur.executemany("INSERT INTO drug_roles VALUES (?, ?)", [
    (1, "Suspect"), (2, "Also taken"), (3, "Interacting")])


# ---------------------------------------------------------------
# 3. SMALL HELPERS
# ---------------------------------------------------------------
def to_int(x):
    """Turn '1' into 1. Give back None if it is empty or strange."""
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def to_date(d):
    """Turn '20240315' into '2024-03-15'."""
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}" if d and len(d) == 8 else None


def age_in_years(value, unit):
    """openFDA gives age plus a unit code. Turn everything into years."""
    if value is None:
        return None
    try:
        value = float(value)
    except ValueError:
        return None
    # how many of this unit fit in one year
    per_year = {"800": 0.1, "801": 1, "802": 12, "803": 52, "804": 365, "805": 8760}
    if unit not in per_year:
        return None                       # a unit we do not know, so skip it
    years = value / per_year[unit]
    return round(years, 1) if 0 <= years <= 120 else None   # drop silly ages


def which_glp1(name):
    """If the drug name has a GLP-1 in it, say which one. Else None."""
    for g in GLP1:
        if g in name:
            return g
    return None


# little memories (dictionaries) so we don't ask the database again and again
drug_ids, maker_ids, reaction_ids = {}, {}, {}


def get_drug_id(name):
    if name not in drug_ids:              # new drug: add it and remember its id
        cur.execute("INSERT INTO drugs (generic_name, glp1_ingredient) VALUES (?, ?)",
                    (name, which_glp1(name)))
        drug_ids[name] = cur.lastrowid
    return drug_ids[name]


def get_maker_id(name):
    if name not in maker_ids:
        cur.execute("INSERT INTO manufacturers (name) VALUES (?)", (name,))
        maker_ids[name] = cur.lastrowid
    return maker_ids[name]


def get_reaction_id(term):
    if term not in reaction_ids:
        cur.execute("INSERT INTO reactions (term) VALUES (?)", (term,))
        reaction_ids[term] = cur.lastrowid
    return reaction_ids[term]


# ---------------------------------------------------------------
# 4. READ EVERY REPORT FILE AND FILL THE TABLES
# ---------------------------------------------------------------
seen = set()                              # report ids we already saved
dupes = 0
files = sorted(f for f in glob.glob(os.path.join("raw", "*.json"))
               if not f.endswith("_daily_counts.json"))

for i, path in enumerate(files, start=1):
    with open(path) as f:
        data = json.load(f)
    reports = data.get("results", [])

    # sample weight: if a month had 1,700 reports and we took 100,
    # each saved report "speaks for" 1,700 / 100 = 17 reports
    meta = data.get("meta", {})
    total, sampled = meta.get("total_in_month"), meta.get("sampled") or len(reports)
    weight = total / sampled if total and sampled else 1.0

    for rep in reports:
        rid = rep.get("safetyreportid")
        date = to_date(rep.get("receivedate"))
        if not rid or not date:
            continue
        if rid in seen:                   # same report in two files: keep only one
            dupes += 1
            continue
        seen.add(rid)

        # --- the report itself ---
        reporter = to_int((rep.get("primarysource") or {}).get("qualification"))
        cur.execute("INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (
            rid, date,
            1 if rep.get("serious") == "1" else 0,
            1 if rep.get("seriousnesshospitalization") == "1" else 0,
            1 if rep.get("seriousnessdeath") == "1" else 0,
            reporter if reporter in (1, 2, 3, 4, 5) else None,   # only codes we know
            rep.get("occurcountry"),
            weight,
        ))

        # --- the patient ---
        p = rep.get("patient", {})
        sex = to_int(p.get("patientsex"))
        cur.execute("INSERT INTO patients VALUES (?, ?, ?)", (
            rid,
            age_in_years(p.get("patientonsetage"), p.get("patientonsetageunit")),
            sex if sex in (0, 1, 2) else None,
        ))

        # --- the LIST of drugs: one row each in report_drugs ---
        for drug in p.get("drug", []):
            ofda = drug.get("openfda", {})
            typed = (drug.get("medicinalproduct") or "UNKNOWN").strip().upper()
            # use FDA's clean generic name if it has one, else the name typed in
            name = (ofda.get("generic_name") or [typed])[0].strip().upper()
            did = get_drug_id(name)

            for company in ofda.get("manufacturer_name", []):   # a list inside the list
                mid = get_maker_id(company.strip())
                cur.execute("INSERT OR IGNORE INTO drug_manufacturers VALUES (?, ?)", (did, mid))

            role = to_int(drug.get("drugcharacterization"))
            cur.execute("INSERT OR IGNORE INTO report_drugs VALUES (?, ?, ?, ?, ?)", (
                rid, did, role if role in (1, 2, 3) else None,
                typed, drug.get("drugindication")))

        # --- the LIST of reactions: one row each in report_reactions ---
        for rx in p.get("reaction", []):
            term = (rx.get("reactionmeddrapt") or "").strip().upper()
            if not term:
                continue
            outcome = to_int(rx.get("reactionoutcome"))
            cur.execute("INSERT OR IGNORE INTO report_reactions VALUES (?, ?, ?)", (
                rid, get_reaction_id(term), outcome if outcome in range(1, 7) else None))

    if i % 50 == 0:
        print(f"read {i} of {len(files)} files...")

# ---------------------------------------------------------------
# 5. THE EXACT DAILY COUNTS (one file per drug)
# ---------------------------------------------------------------
for g in GLP1:
    path = os.path.join("raw", f"{g.lower()}_daily_counts.json")
    if not os.path.exists(path):
        continue
    with open(path) as f:
        rows = json.load(f).get("results", [])
    did = get_drug_id(g)
    cur.executemany("INSERT OR IGNORE INTO daily_counts VALUES (?, ?, ?)",
                    [(did, to_date(r["time"]), r["count"]) for r in rows])

con.commit()

# ---------------------------------------------------------------
# 6. QUICK CHECK: how many rows in each table
# ---------------------------------------------------------------
print(f"\nSkipped {dupes:,} duplicate reports\n")
tables = [t for (t,) in cur.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
for t in tables:
    n = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    print(f"{t:20s} {n:>9,} rows")
con.close()