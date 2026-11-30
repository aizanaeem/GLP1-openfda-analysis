"""
Step 5: Answer the same project questions using pandas and compare
the results with our SQL queries.
To run this file: python 05_pandas_queries.py
We are using pandas to answer the same 5 questions we answered
in Step 4 using SQL. After that, we compare both results to make
sure the answers match.
We use pandas methods that do the same work as SQL:
- SQL JOIN is done using pandas .merge()
- SQL GROUP BY is done using pandas .groupby()
- SQL CASE is done using pandas np.select()
If both methods give us the same results, it helps us make sure
our answers are correct.
"""

import sqlite3
import importlib
import numpy as np
import pandas as pd

# loading our SQL file
sql = importlib.import_module("04_sql_queries")

# ---------- load every table one time into pandas ----------
with sqlite3.connect("glp1.db") as con:
    t = {name: pd.read_sql_query(f"SELECT * FROM {name}", con)
         for name in ["reports", "patients", "drugs", "report_drugs", "reactions",
                      "report_reactions", "sexes", "daily_counts"]}

reports = t["reports"].copy()
reports["year"] = reports["receive_date"].str[:4]
w = "sample_weight"


def wavg(df, col):
    """Weighted average: sum(weight * value) / sum(weight)."""
    return (df[w] * df[col]).sum() / df[w].sum()


# one row per report where a GLP-1 is the suspect drug 
glp1 = (t["report_drugs"]
        .merge(t["drugs"], on="drug_id")
        .query("glp1_ingredient.notna() and role_id == 1", engine="python")
        [["report_id", "glp1_ingredient"]]
        .drop_duplicates()
        .rename(columns={"glp1_ingredient": "drug"}))


def reason_group(indication):
    """Sort each reason into 4 groups (same rules as the SQL CASE)."""
    up = indication.fillna("").str.upper()
    return np.select(
        [indication.isna() | up.str.contains("UNKNOWN"),
         up.str.contains("WEIGHT") | up.str.contains("OBES"),
         up.str.contains("DIABET") | up.str.contains("GLUCOSE")
         | up.str.contains("GLYCOSYLATED") | up.str.contains("INSULIN")],
        ["Unknown", "Weight loss", "Diabetes"],
        default="Other")


# ---------- the same 5 questions ----------
def q1a():
    df = t["daily_counts"].merge(t["drugs"], on="drug_id")
    df["year"] = df["receive_date"].str[:4]
    df = df[df["year"].between("2019", "2025")]
    out = (df.groupby(["year", "glp1_ingredient"])["n_reports"].sum()
             .reset_index().rename(columns={"glp1_ingredient": "drug", "n_reports": "reports"}))
    return out


def q1b():
    df = glp1.merge(reports, on="report_id").merge(t["patients"], on="report_id")
    df = df.dropna(subset=["age_years"])
    out = (df.groupby(["year", "drug"])
             .apply(lambda g: pd.Series({"patients_with_age": len(g),
                                         "avg_age": round(wavg(g, "age_years"), 1)}),
                    include_groups=False)
             .reset_index())
    return out


def _reasons():
    df = (t["report_drugs"].merge(t["drugs"], on="drug_id")
          .query("glp1_ingredient.notna() and role_id == 1", engine="python")
          .merge(reports[["report_id", "year", w]], on="report_id"))
    df["reason"] = reason_group(df["indication"])
    return df


def _share(g, group):
    known = g[g["reason"] != "Unknown"]
    return round(100 * known.loc[known["reason"] == group, w].sum() / known[w].sum(), 1)


def q2a():
    df = _reasons().rename(columns={"glp1_ingredient": "drug"})
    out = (df.groupby("drug")
             .apply(lambda g: pd.Series({
                 "known_reason": (g["reason"] != "Unknown").sum(),
                 "pct_weight_loss": _share(g, "Weight loss"),
                 "pct_diabetes": _share(g, "Diabetes")}), include_groups=False)
             .reset_index())
    return out


def q2b():
    df = (t["report_drugs"][t["report_drugs"]["role_id"] == 1]
          .merge(reports[["report_id", "year", w]], on="report_id"))
    df = df[df["product_name"].fillna("").str.upper().str.startswith("OZEMPIC")].copy()
    df["reason"] = reason_group(df["indication"])
    out = (df.groupby("year")
             .apply(lambda g: pd.Series({
                 "known_reason": (g["reason"] != "Unknown").sum(),
                 "pct_weight_loss": _share(g, "Weight loss")}), include_groups=False)
             .reset_index())
    return out


def q3a():
    df = glp1[glp1["drug"].isin(["SEMAGLUTIDE", "TIRZEPATIDE"])].merge(reports, on="report_id")
    out = (df.groupby("drug")
             .apply(lambda g: pd.Series({
                 "reports_in_sample": len(g),
                 "pct_serious": round(100 * wavg(g, "serious"), 1),
                 "pct_hospitalized": round(100 * wavg(g, "hospitalized"), 1),
                 "pct_died": round(100 * wavg(g, "died"), 1)}), include_groups=False)
             .reset_index())
    return out


def q3b():
    base = glp1.merge(reports[["report_id", w]], on="report_id")
    totals = base.groupby("drug")[w].sum().rename("total_w")
    df = (base[base["drug"].isin(["SEMAGLUTIDE", "TIRZEPATIDE"])]
          .merge(t["report_reactions"], on="report_id")
          .merge(t["reactions"], on="reaction_id"))
    counts = (df.groupby(["drug", "term"])
                .agg(reports_in_sample=("report_id", "size"), wsum=(w, "sum"))
                .reset_index().rename(columns={"term": "reaction"})
                .join(totals, on="drug"))
    counts["pct_of_reports"] = (100 * counts["wsum"] / counts["total_w"]).round(1)
    counts = counts.sort_values(["drug", "wsum", "reaction"], ascending=[True, False, True])
    counts["rank"] = counts.groupby("drug").cumcount() + 1      # 1, 2, 3... inside each drug
    out = counts[counts["rank"] <= 10]
    return out[["drug", "rank", "reaction", "reports_in_sample", "pct_of_reports"]]


def q4a():
    per_report = (glp1[["report_id"]]
                  .merge(t["report_reactions"][["report_id", "reaction_id"]], on="report_id")
                  .drop_duplicates())
    df = per_report.merge(reports, on="report_id").merge(t["reactions"], on="reaction_id")
    df = df[df["term"] != "HOSPITALISATION"]
    out = (df.groupby("term")
             .apply(lambda g: pd.Series({
                 "reports_in_sample": len(g),
                 "pct_hospitalized": round(100 * wavg(g, "hospitalized"), 1)}), include_groups=False)
             .reset_index().rename(columns={"term": "reaction"}))
    out = out[out["reports_in_sample"] >= 100]
    return out.sort_values("pct_hospitalized", ascending=False).head(15)


def q4b():
    df = (glp1[["report_id"]].drop_duplicates()
          .merge(reports, on="report_id")
          .merge(t["patients"], on="report_id")
          .merge(t["sexes"], on="sex_id"))
    df = df[df["age_years"].notna() & df["label"].isin(["Male", "Female"])].copy()
    df["age_group"] = pd.cut(df["age_years"], bins=[-np.inf, 30, 45, 65, np.inf], right=False,
                             labels=["1) Under 30", "2) 30-44", "3) 45-64", "4) 65+"]).astype(str)
    out = (df.groupby(["age_group", "label"])
             .apply(lambda g: pd.Series({
                 "reports_in_sample": len(g),
                 "pct_serious": round(100 * wavg(g, "serious"), 1)}), include_groups=False)
             .reset_index().rename(columns={"label": "sex"}))
    return out


def q5():
    others = (glp1[["report_id"]]
              .merge(t["report_drugs"].query("role_id == 2"), on="report_id")
              .merge(t["drugs"], on="drug_id"))
    others = (others[others["glp1_ingredient"].isna()][["report_id", "generic_name"]]
              .drop_duplicates().rename(columns={"generic_name": "other_drug"}))
    df = others.merge(reports, on="report_id")
    out = (df.groupby("other_drug")
             .apply(lambda g: pd.Series({
                 "reports_in_sample": len(g),
                 "est_serious_reports": round((g[w] * g["serious"]).sum()),
                 "pct_serious": round(100 * wavg(g, "serious"), 1)}), include_groups=False)
             .reset_index())
    out = out[out["reports_in_sample"] >= 100]
    return out.sort_values("est_serious_reports", ascending=False).head(10)


def q5_baseline():
    df = glp1[["report_id"]].drop_duplicates().merge(reports, on="report_id")
    return pd.DataFrame({"glp1_reports_in_sample": [len(df)],
                         "pct_serious": [round(100 * wavg(df, "serious"), 1)]})


# ---------- compare pandas with SQL ----------
def same(a, b):
    """True if two tables hold the same values. Numbers may differ by tiny rounding (<= 0.1)."""
    b = b[a.columns]
    if len(a) != len(b):
        return False
    text_cols = [c for c in a.columns if not pd.api.types.is_numeric_dtype(a[c])]
    a = a.sort_values(list(a.columns)).reset_index(drop=True)
    b = b.sort_values(list(b.columns)).reset_index(drop=True)
    for c in a.columns:
        if c in text_cols:
            if not (a[c].astype(str) == b[c].astype(str)).all():
                return False
        elif not np.allclose(a[c].astype(float), b[c].astype(float), atol=0.11):
            return False
    return True


if __name__ == "__main__":
    checks = [("Q1a", q1a), ("Q1b", q1b), ("Q2a", q2a), ("Q2b", q2b), ("Q3a", q3a),
              ("Q3b", q3b), ("Q4a", q4a), ("Q4b", q4b), ("Q5", q5), ("Q5_baseline", q5_baseline)]
    for name, fn in checks:
        ok = same(sql.run_sql(name), fn())
        print(f"{name:12s} SQL and pandas match?  {'YES' if ok else 'NO  <-- look into this'}")