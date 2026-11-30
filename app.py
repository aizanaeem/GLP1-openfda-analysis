"""
Step 7: We are creating a small Dash website to show our 5 charts with
simple explanations that everyone can understand.
To run this file: python app.py
We will be able to open that dash app in our browser 
The website gets all the data from glp1.db, which is the database
we created earlier. It displays our 5 charts along with simple
notes to help the public understand the results.
"""


import importlib
from dash import Dash, html, dcc

# reusing the exact same charts from our past file 06_charts.py
charts = importlib.import_module("06_charts")

# One item per chart: the question, the chart, what we found from our
# analysis, and what our stakeholder (the hospital committee) could do about it.
# The app shows this text on the page under each chart.
SECTIONS = [
    ("Q1", "How fast are reports growing, and are patients getting younger?",
     "Reports for tirzepatide (Mounjaro/Zepbound) jumped from about 5,000 in 2022 to "
     "over 62,000 in 2025. Semaglutide (Ozempic) grew about 12 times since 2019, while "
     "the older drug dulaglutide (Trulicity) is fading. Tirzepatide patients are also "
     "the youngest, about 48 to 55 years old on average, compared with about 60 for dulaglutide.",
     "Plan more pharmacist time for the newest drugs, and expect younger patients "
     "who may be using them for weight loss."),
    ("Q2", "Are diabetes drugs being used for weight loss?",
     "Ozempic is approved for diabetes, but among reports that say why it was used, "
     "the share for weight loss rose from about 5% in 2019 to about 20% in 2022 and 2023, "
     "and stayed around 13 to 17% after. Across all reports, weight loss was the reason "
     "for 46% of tirzepatide, 33% of liraglutide, 15% of semaglutide and 2% of dulaglutide.",
     "Set clear rules for when these drugs may be prescribed for weight loss, "
     "and check that patients have the right diagnosis."),
    ("Q3", "How do semaglutide and tirzepatide compare?",
     "About 52% of semaglutide reports were serious, compared with 18% for tirzepatide. "
     "Semaglutide reports are mostly stomach problems: nausea, vomiting, diarrhea and "
     "slowed stomach emptying. For tirzepatide, the number one problem is dosing mistakes "
     "(about 21% of reports say the wrong dose was given), plus injection-site pain and bleeding.",
     "Teach every tirzepatide patient how to use the pen, and watch semaglutide "
     "patients for stomach symptoms that get worse."),
    ("Q4", "Which problems most often send people to the hospital?",
     "Intestinal blockage (77%), sudden kidney injury (75%), a slowed-down gut (72%), "
     "diabetic ketoacidosis (72%), gallstones (67%) and acute pancreatitis (62%) were the "
     "reactions most often linked to a hospital stay. Men aged 45 and older had the "
     "highest share of serious reports (about 36 to 37%).",
     "Train staff to spot these warning signs early, such as severe belly pain, "
     "vomiting that won't stop, or very little urine, especially in older men."),
    ("Q5", "Which other medicines show up in serious reports?",
     "Overall, about 27% of GLP-1 reports were serious. But when the report also listed "
     "cholesterol drugs (statins), stomach-acid drugs, gabapentin or aspirin, 80 to 93% "
     "were serious. Metformin, the most common partner drug, was close to normal (45%). "
     "This probably reflects older, sicker patients with many conditions, so it is a "
     "signal to watch, not proof that these drug pairs are dangerous.",
     "Give extra follow-up to GLP-1 patients who take many other medicines."),
]

app = Dash(__name__)
app.title = "GLP-1 Side Effects: What FDA Reports Show"

blocks = []
for key, question, finding, action in SECTIONS:
    blocks.append(html.Div(className="section", children=[
        html.H2(question),
        dcc.Graph(figure=charts.ALL_CHARTS[key]()),
        html.P([html.B("What we found: "), finding]),
        html.P([html.B("What a hospital could do: "), action]),
    ]))

app.layout = html.Div(style={"maxWidth": "1050px", "margin": "auto", "padding": "20px",
                             "fontFamily": "Arial, sans-serif", "lineHeight": "1.6"}, children=[
    html.H1("GLP-1 Drugs and Side Effects: What FDA Reports Show"),
    html.P("Ozempic, Wegovy, Mounjaro and similar GLP-1 drugs started as diabetes medicines "
           "and are now widely used for weight loss. We studied side-effect reports sent to the "
           "U.S. Food and Drug Administration (FDA) from 2019 to 2025 to help a hospital decide "
           "which drug to prefer and which patients to watch more closely."),
    html.P(["Data: openFDA drug adverse event API, pulled November 2026. ",
            "Yearly totals use FDA's exact counts; other results use a weighted random "
            "sample of about 26,000 reports."], style={"color": "#555"}),
    *blocks,
    html.H2("Please keep in mind"),
    html.Ul([
        html.Li("A report means something happened while a person was taking the drug. "
                "It does not prove the drug caused it."),
        html.Li("More reports can simply mean more people use the drug, or that it was in the news."),
        html.Li("Wegovy reports were not tagged with their ingredient name in openFDA, "
                "so semaglutide's weight-loss use is likely higher than shown."),
        html.Li("About 40% of reports had no age listed."),
    ]),
])

if __name__ == "__main__":
    app.run(debug=True)