"""
Step 4 of the project: answer the 5 questions with SQL (SQLite).

How to run:  python 04_sql_queries.py

Some questions have two parts (a and b), so there are 9 queries in total.
Every query only looks at reports where a GLP-1 is the "suspect" drug.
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

# Q1a: exact yearly totals, from the daily counts table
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

# Q1b: average age per year (only patients whose age is known)
QUERIES["Q1b"] = "WITH " + GLP1_REPORTS + """
SELECT strftime('%Y', r.receive_date) AS year,
       g.drug,
       COUNT(p.age_years)             AS patients_with_age,
       ROUND(AVG(p.age_years), 1)     AS avg_age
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

# Q2a: for each GLP-1, the share of KNOWN reasons that are weight loss
QUERIES["Q2a"] = """
WITH reasons AS (
    SELECT d.glp1_ingredient AS drug, """ + REASON_GROUP + """ AS reason
    FROM report_drugs rd
    JOIN drugs d ON d.drug_id = rd.drug_id
    WHERE d.glp1_ingredient IS NOT NULL AND rd.role_id = 1
)
SELECT drug,
       SUM(reason <> 'Unknown')                        AS known_reason,
       SUM(reason = 'Weight loss')                     AS weight_loss,
       SUM(reason = 'Diabetes')                        AS diabetes,
       ROUND(100.0 * SUM(reason = 'Weight loss')
                   / SUM(reason <> 'Unknown'), 1)      AS pct_weight_loss
FROM reasons
GROUP BY drug
ORDER BY pct_weight_loss DESC;
"""

# Q2b: Ozempic only (a diabetes brand). Is weight-loss use growing each year?
QUERIES["Q2b"] = """
WITH reasons AS (
    SELECT strftime('%Y', r.receive_date) AS year, """ + REASON_GROUP + """ AS reason
    FROM report_drugs rd
    JOIN reports r ON r.report_id = rd.report_id
    WHERE UPPER(rd.product_name) LIKE 'OZEMPIC%' AND rd.role_id = 1
)
SELECT year,
       SUM(reason <> 'Unknown')                        AS known_reason,
       SUM(reason = 'Weight loss')                     AS weight_loss,
       ROUND(100.0 * SUM(reason = 'Weight loss')
                   / SUM(reason <> 'Unknown'), 1)      AS pct_weight_loss
FROM reasons
GROUP BY year
ORDER BY year;
"""

# ------------------------------------------------------------------
# Q3. Semaglutide vs tirzepatide: common reactions and seriousness
# ------------------------------------------------------------------

# Q3a: share of reports that were serious, led to hospital, or death
QUERIES["Q3a"] = "WITH " + GLP1_REPORTS + """
SELECT g.drug,
       COUNT(*)                                AS reports,
       ROUND(100.0 * AVG(r.serious), 1)        AS pct_serious,
       ROUND(100.0 * AVG(r.hospitalized), 1)   AS pct_hospitalized,
       ROUND(100.0 * AVG(r.died), 1)           AS pct_died
FROM glp1_reports g
JOIN reports r ON r.report_id = g.report_id
WHERE g.drug IN ('SEMAGLUTIDE', 'TIRZEPATIDE')
GROUP BY g.drug;
"""

# Q3b: top 10 reactions for each, as a % of that drug's reports.
# ROW_NUMBER() OVER (PARTITION BY ...) is a window function: it ranks
# reactions separately inside each drug.
QUERIES["Q3b"] = "WITH " + GLP1_REPORTS + """,
totals AS (
    SELECT drug, COUNT(*) AS n FROM glp1_reports GROUP BY drug
),
counts AS (
    SELECT g.drug, x.term AS reaction, COUNT(*) AS reports
    FROM glp1_reports g
    JOIN report_reactions rr ON rr.report_id  = g.report_id
    JOIN reactions x         ON x.reaction_id = rr.reaction_id
    WHERE g.drug IN ('SEMAGLUTIDE', 'TIRZEPATIDE')
    GROUP BY g.drug, x.term
),
ranked AS (
    SELECT c.*, ROUND(100.0 * c.reports / t.n, 1) AS pct_of_reports,
           ROW_NUMBER() OVER (PARTITION BY c.drug
                              ORDER BY c.reports DESC, c.reaction) AS rank
    FROM counts c JOIN totals t ON t.drug = c.drug
)
SELECT drug, rank, reaction, reports, pct_of_reports
FROM ranked
WHERE rank <= 10
ORDER BY drug, rank;
"""

# ------------------------------------------------------------------
# Q4. Which reactions most often lead to hospital, and who is most at risk?
# ------------------------------------------------------------------

# Q4a: reactions with the highest hospital rate (only reactions in 100+ reports)
QUERIES["Q4a"] = "WITH " + GLP1_REPORTS + """
SELECT x.term                                  AS reaction,
       COUNT(DISTINCT g.report_id)             AS reports,
       ROUND(100.0 * AVG(r.hospitalized), 1)   AS pct_hospitalized
FROM glp1_reports g
JOIN reports r           ON r.report_id   = g.report_id
JOIN report_reactions rr ON rr.report_id  = g.report_id
JOIN reactions x         ON x.reaction_id = rr.reaction_id
WHERE x.term <> 'HOSPITALISATION'
GROUP BY x.term
HAVING COUNT(DISTINCT g.report_id) >= 100
ORDER BY pct_hospitalized DESC
LIMIT 15;
"""

# Q4b: share of serious reports by age group and sex
QUERIES["Q4b"] = "WITH " + GLP1_REPORTS + """
SELECT CASE
           WHEN p.age_years < 30 THEN '1) Under 30'
           WHEN p.age_years < 45 THEN '2) 30-44'
           WHEN p.age_years < 65 THEN '3) 45-64'
           ELSE                       '4) 65+'
       END                                 AS age_group,
       s.label                             AS sex,
       COUNT(DISTINCT g.report_id)         AS reports,
       ROUND(100.0 * AVG(r.serious), 1)    AS pct_serious
FROM glp1_reports g
JOIN reports  r ON r.report_id = g.report_id
JOIN patients p ON p.report_id = g.report_id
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
       COUNT(*)                            AS reports_with_it,
       SUM(r.serious)                      AS serious_reports,
       ROUND(100.0 * AVG(r.serious), 1)    AS pct_serious
FROM others o
JOIN reports r ON r.report_id = o.report_id
GROUP BY o.other_drug
HAVING COUNT(*) >= 100
ORDER BY serious_reports DESC
LIMIT 10;
"""

# for comparison: the serious rate across ALL GLP-1 reports
QUERIES["Q5_baseline"] = "WITH " + GLP1_REPORTS + """
SELECT COUNT(DISTINCT g.report_id)       AS all_glp1_reports,
       ROUND(100.0 * AVG(r.serious), 1)  AS pct_serious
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