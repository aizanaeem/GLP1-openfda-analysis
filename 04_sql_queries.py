"""
Step 4 of the project: answer the 5 questions with SQL (SQLite).

How to run:  python 04_sql_queries.py

Some questions have two parts (a and b), so there are 9 queries in total.
Every query only looks at reports where a GLP-1 is the "suspect" drug.

Version 2: weighted results.
    We sampled 100 reports every month, but busy months (like 2025) have far
    more reports than quiet months (like 2019). So each report gets a
    sample_weight = (reports that month) / (reports we sampled that month).
    Percentages and averages use these weights, so every month counts as much
    as it really should.
    Weighted average = SUM(weight * value) / SUM(weight)
"""
import sqlite3
import pandas as pd

DB = "glp1.db"
pd.set_option("display.width", 140)

# This small piece is used by many queries, so we keep it in one place.
# It gives one row per report where a GLP-1 is the suspect drug (role 1).
GLP1_REPORTS = """
glp1_reports AS (
    SELECT DISTINCT rd.report_id, d.glp1_ingredient AS drug
    FROM report_drugs rd
    JOIN drugs d ON d.drug_id = rd.drug_id
    WHERE d.glp1_ingredient IS NOT NULL AND rd.role_id = 1
)
"""

QUERIES = {}

# ------------------------------------------------------------------
# Q1. How has the number of reports changed each year, and are
#     patients getting younger?
# ------------------------------------------------------------------

# Q1a: exact yearly totals, from the daily counts table (no sample, no weights needed)
QUERIES["Q1a"] = """
SELECT strftime('%Y', dc.receive_date) AS year,
       d.glp1_ingredient               AS drug,
       SUM(dc.n_reports)               AS reports
FROM daily_counts dc
JOIN drugs d ON d.drug_id = dc.drug_id
WHERE strftime('%Y', dc.receive_date) BETWEEN '2019' AND '2025'
GROUP BY year, drug
ORDER BY year, drug;
"""

# Q1b: weighted average age per year (only patients whose age is known)
QUERIES["Q1b"] = "WITH " + GLP1_REPORTS + """
SELECT strftime('%Y', r.receive_date)                                   AS year,
       g.drug,
       COUNT(p.age_years)                                               AS patients_with_age,
       ROUND(SUM(r.sample_weight * p.age_years) / SUM(r.sample_weight), 1) AS avg_age
FROM glp1_reports g
JOIN reports  r ON r.report_id = g.report_id
JOIN patients p ON p.report_id = g.report_id
WHERE p.age_years IS NOT NULL
GROUP BY year, g.drug
ORDER BY year, g.drug;
"""

# ------------------------------------------------------------------
# Q2. How often are these drugs reported as used for weight loss?
# ------------------------------------------------------------------

# This sorts each "reason" (indication) into 4 simple groups.
# UPPER() fixes the mixed capital letters we found while exploring.
REASON_GROUP = """
CASE
    WHEN rd.indication IS NULL
      OR UPPER(rd.indication) LIKE '%UNKNOWN%'      THEN 'Unknown'
    WHEN UPPER(rd.indication) LIKE '%WEIGHT%'
      OR UPPER(rd.indication) LIKE '%OBES%'         THEN 'Weight loss'
    WHEN UPPER(rd.indication) LIKE '%DIABET%'
      OR UPPER(rd.indication) LIKE '%GLUCOSE%'
      OR UPPER(rd.indication) LIKE '%GLYCOSYLATED%'
      OR UPPER(rd.indication) LIKE '%INSULIN%'      THEN 'Diabetes'
    ELSE 'Other'
END
"""

# Q2a: for each GLP-1, the weighted share of KNOWN reasons that are weight loss
QUERIES["Q2a"] = """
WITH reasons AS (
    SELECT d.glp1_ingredient AS drug, r.sample_weight AS w, """ + REASON_GROUP + """ AS reason
    FROM report_drugs rd
    JOIN drugs d   ON d.drug_id   = rd.drug_id
    JOIN reports r ON r.report_id = rd.report_id
    WHERE d.glp1_ingredient IS NOT NULL AND rd.role_id = 1
)
SELECT drug,
       SUM(reason <> 'Unknown')                                        AS known_reason,
       ROUND(100.0 * SUM(w * (reason = 'Weight loss'))
                   / SUM(w * (reason <> 'Unknown')), 1)                AS pct_weight_loss,
       ROUND(100.0 * SUM(w * (reason = 'Diabetes'))
                   / SUM(w * (reason <> 'Unknown')), 1)                AS pct_diabetes
FROM reasons
GROUP BY drug
ORDER BY pct_weight_loss DESC;
"""

# Q2b: Ozempic only (a diabetes brand). Is weight-loss use growing each year?
QUERIES["Q2b"] = """
WITH reasons AS (
    SELECT strftime('%Y', r.receive_date) AS year, r.sample_weight AS w,
           """ + REASON_GROUP + """ AS reason
    FROM report_drugs rd
    JOIN reports r ON r.report_id = rd.report_id
    WHERE UPPER(rd.product_name) LIKE 'OZEMPIC%' AND rd.role_id = 1
)
SELECT year,
       SUM(reason <> 'Unknown')                                        AS known_reason,
       ROUND(100.0 * SUM(w * (reason = 'Weight loss'))
                   / SUM(w * (reason <> 'Unknown')), 1)                AS pct_weight_loss
FROM reasons
GROUP BY year
ORDER BY year;
"""

# ------------------------------------------------------------------
# Q3. Semaglutide vs tirzepatide: common reactions and seriousness
# ------------------------------------------------------------------

# Q3a: weighted share of reports that were serious, led to hospital, or death
QUERIES["Q3a"] = "WITH " + GLP1_REPORTS + """
SELECT g.drug,
       COUNT(*)                                                               AS reports_in_sample,
       ROUND(100.0 * SUM(r.sample_weight * r.serious)      / SUM(r.sample_weight), 1) AS pct_serious,
       ROUND(100.0 * SUM(r.sample_weight * r.hospitalized) / SUM(r.sample_weight), 1) AS pct_hospitalized,
       ROUND(100.0 * SUM(r.sample_weight * r.died)         / SUM(r.sample_weight), 1) AS pct_died
FROM glp1_reports g
JOIN reports r ON r.report_id = g.report_id
WHERE g.drug IN ('SEMAGLUTIDE', 'TIRZEPATIDE')
GROUP BY g.drug;
"""

# Q3b: top 10 reactions for each, as a weighted % of that drug's reports.
# ROW_NUMBER() OVER (PARTITION BY ...) is a window function: it ranks
# reactions separately inside each drug.
QUERIES["Q3b"] = "WITH " + GLP1_REPORTS + """,
totals AS (
    SELECT g.drug, SUM(r.sample_weight) AS total_w
    FROM glp1_reports g JOIN reports r ON r.report_id = g.report_id
    GROUP BY g.drug
),
counts AS (
    SELECT g.drug, x.term AS reaction,
           COUNT(*)             AS reports_in_sample,
           SUM(r.sample_weight) AS w
    FROM glp1_reports g
    JOIN reports r           ON r.report_id   = g.report_id
    JOIN report_reactions rr ON rr.report_id  = g.report_id
    JOIN reactions x         ON x.reaction_id = rr.reaction_id
    WHERE g.drug IN ('SEMAGLUTIDE', 'TIRZEPATIDE')
    GROUP BY g.drug, x.term
),
ranked AS (
    SELECT c.drug, c.reaction, c.reports_in_sample,
           ROUND(100.0 * c.w / t.total_w, 1) AS pct_of_reports,
           ROW_NUMBER() OVER (PARTITION BY c.drug
                              ORDER BY c.w DESC, c.reaction) AS rank
    FROM counts c JOIN totals t ON t.drug = c.drug
)
SELECT drug, rank, reaction, reports_in_sample, pct_of_reports
FROM ranked
WHERE rank <= 10
ORDER BY drug, rank;
"""

# ------------------------------------------------------------------
# Q4. Which reactions most often lead to hospital, and who is most at risk?
# ------------------------------------------------------------------

# Q4a: reactions with the highest (weighted) hospital rate, only reactions in 100+ sampled reports.
# "HOSPITALISATION" is left out because it is not a real reaction (always 100%).
QUERIES["Q4a"] = "WITH " + GLP1_REPORTS + """,
per_report AS (      -- one row per (report, reaction), even if a report has 2 GLP-1s
    SELECT DISTINCT g.report_id, rr.reaction_id
    FROM glp1_reports g
    JOIN report_reactions rr ON rr.report_id = g.report_id
)
SELECT x.term                                                                AS reaction,
       COUNT(*)                                                              AS reports_in_sample,
       ROUND(100.0 * SUM(r.sample_weight * r.hospitalized) / SUM(r.sample_weight), 1) AS pct_hospitalized
FROM per_report pr
JOIN reports r   ON r.report_id   = pr.report_id
JOIN reactions x ON x.reaction_id = pr.reaction_id
WHERE x.term <> 'HOSPITALISATION'
GROUP BY x.term
HAVING COUNT(*) >= 100
ORDER BY pct_hospitalized DESC
LIMIT 15;
"""

# Q4b: weighted share of serious reports by age group and sex
QUERIES["Q4b"] = "WITH " + GLP1_REPORTS + """,
one_per_report AS (SELECT DISTINCT report_id FROM glp1_reports)
SELECT CASE
           WHEN p.age_years < 30 THEN '1) Under 30'
           WHEN p.age_years < 45 THEN '2) 30-44'
           WHEN p.age_years < 65 THEN '3) 45-64'
           ELSE                       '4) 65+'
       END                                                                   AS age_group,
       s.label                                                               AS sex,
       COUNT(*)                                                              AS reports_in_sample,
       ROUND(100.0 * SUM(r.sample_weight * r.serious) / SUM(r.sample_weight), 1) AS pct_serious
FROM one_per_report o
JOIN reports  r ON r.report_id = o.report_id
JOIN patients p ON p.report_id = o.report_id
JOIN sexes    s ON s.sex_id    = p.sex_id
WHERE p.age_years IS NOT NULL AND s.label IN ('Male', 'Female')
GROUP BY age_group, sex
ORDER BY age_group, sex;
"""

# ------------------------------------------------------------------
# Q5. Which other drugs show up most often alongside GLP-1s
#     in serious reports?
# ------------------------------------------------------------------
QUERIES["Q5"] = "WITH " + GLP1_REPORTS + """,
others AS (
    SELECT DISTINCT g.report_id, d.generic_name AS other_drug
    FROM glp1_reports g
    JOIN report_drugs rd ON rd.report_id = g.report_id
    JOIN drugs d         ON d.drug_id    = rd.drug_id
    WHERE rd.role_id = 2 AND d.glp1_ingredient IS NULL   -- "also taken", not a GLP-1
)
SELECT o.other_drug,
       COUNT(*)                                                              AS reports_in_sample,
       ROUND(SUM(r.sample_weight * r.serious))                               AS est_serious_reports,
       ROUND(100.0 * SUM(r.sample_weight * r.serious) / SUM(r.sample_weight), 1) AS pct_serious
FROM others o
JOIN reports r ON r.report_id = o.report_id
GROUP BY o.other_drug
HAVING COUNT(*) >= 100
ORDER BY est_serious_reports DESC
LIMIT 10;
"""

# for comparison: the weighted serious rate across ALL GLP-1 reports
QUERIES["Q5_baseline"] = "WITH " + GLP1_REPORTS + """
SELECT COUNT(*)                                                              AS glp1_reports_in_sample,
       ROUND(100.0 * SUM(r.sample_weight * r.serious) / SUM(r.sample_weight), 1) AS pct_serious
FROM (SELECT DISTINCT report_id FROM glp1_reports) g
JOIN reports r ON r.report_id = g.report_id;
"""


def run_sql(name):
    """Run one query by its name and give back the answer as a table."""
    with sqlite3.connect(DB) as con:
        return pd.read_sql_query(QUERIES[name], con)


if __name__ == "__main__":
    for name in QUERIES:
        print(f"\n===== {name} =====")
        print(run_sql(name).to_string(index=False))