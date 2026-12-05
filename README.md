# GLP-1 Drugs and Their Side Effects

EAS 503 Final Project, University at Buffalo, Fall 2026

**Team:** Nuzhat Khan · Aiza Naeem · Purigi Subramanyam Sai Kumar

## What this project is about

GLP-1 drugs like Ozempic and Mounjaro started as diabetes medicines and are now widely used for weight loss.
We studied side-effect reports sent to the FDA for four GLP-1 drugs (semaglutide, tirzepatide, liraglutide and dulaglutide) from 2019 to 2025.

**Stakeholder:** a hospital's Pharmacy and Therapeutics (P&T) Committee, the group that decides which drugs the hospital prefers and how patients on them are monitored.

## Our five questions

1. How fast are GLP-1 reports growing, and are patients getting younger?
2. How often are diabetes drugs like Ozempic used for weight loss?
3. How do semaglutide (Ozempic) and tirzepatide (Mounjaro) compare?
4. Which problems lead to a hospital stay, and who is most at risk?
5. Which other medicines show up most in serious reports?

## What's in this repo

| File | What it does |
|---|---|
| `01_fetch_data.py` | Downloads reports from the openFDA API (random sample each month) |
| `02_build_database.py` | Builds the SQLite database (13 tables, 3NF) |
| `03_explore.py` | Quick checks on the data |
| `04_sql_queries.py` | Answers the 5 questions in SQL (SQLite) |
| `05_pandas_queries.py` | Answers the same questions in pandas and checks they match |
| `06_charts.py` | Makes the 5 Plotly charts |
| `app.py` | Dash app that shows all findings for the public |
| `check_serious.py` | Checks our sample against the FDA's exact counts |
| `charts/` | The charts saved as HTML |
| `Main_Report_GLP1.pdf` | Report for the P&T Committee (non-technical) |
| `Technical_Appendix_GLP1.pdf` | Technical details: data, sampling, 3NF normalization, queries |
| `Notes/worklog.txt.txt` | Our step-by-step work log |

## How to run it

You need Python 3.9 or higher.

1. Install the libraries:
   ```
   pip install requests pandas numpy plotly dash
   ```
2. Get a free API key from openFDA: https://open.fda.gov/apis/authentication/

3. Run the scripts in order:
   ```
   python 01_fetch_data.py
   python 02_build_database.py
   python 04_sql_queries.py
   python 05_pandas_queries.py
   python 06_charts.py
   ```
   Downloading the data takes a while.
4. Start the Dash app:
   ```
   python app.py
   ```
   Then open http://127.0.0.1:8050 in your browser.

## Please keep in mind

- A report shows something happened while a person was taking the drug. It does not prove the drug caused it.
- Most results come from a random sample of 26,200 reports, weighted so every month counts fairly. We checked it against the FDA's exact totals.
- Data source: openFDA drug adverse event API (https://open.fda.gov/apis/drug/event/).

