"""
taking a first look inside the database before answering questions. Exploring the data 
Run:  python 03_explore.py
"""
import sqlite3
import pandas as pd

con = sqlite3.connect("glp1.db")
pd.set_option("display.width", 120)


def show(title, sql):
    """Run a small SQL query and print the answer with a title."""
    print(f"\n===== {title} =====")
    print(pd.read_sql_query(sql, con).to_string(index=False))


# how many reports have each GLP-1 as the suspect drug
show("Reports per GLP-1 (suspect drug)", """
SELECT d.glp1_ingredient AS drug, COUNT(DISTINCT rd.report_id) AS reports
FROM report_drugs rd JOIN drugs d ON d.drug_id = rd.drug_id
WHERE d.glp1_ingredient IS NOT NULL AND rd.role_id = 1
GROUP BY drug ORDER BY reports DESC;
""")

# the most common reasons people took a GLP-1 (we need it for Q2)
show("Top 25 reasons (indications) for GLP-1s", """
SELECT rd.indication, COUNT(*) AS n
FROM report_drugs rd JOIN drugs d ON d.drug_id = rd.drug_id
WHERE d.glp1_ingredient IS NOT NULL AND rd.role_id = 1
GROUP BY rd.indication ORDER BY n DESC LIMIT 25;
""")

# the names people typed for semaglutide (Ozempic? Wegovy?)
show("Top 15 typed names for semaglutide", """
SELECT rd.product_name, COUNT(*) AS n
FROM report_drugs rd JOIN drugs d ON d.drug_id = rd.drug_id
WHERE d.glp1_ingredient = 'SEMAGLUTIDE' AND rd.role_id = 1
GROUP BY rd.product_name ORDER BY n DESC LIMIT 15;
""")

# how much patient info is missing
show("How many patients have an age and a sex", """
SELECT COUNT(*) AS patients,
       SUM(age_years IS NOT NULL) AS have_age,
       SUM(sex_id IN (1, 2))      AS have_sex
FROM patients;
""")

con.close()
