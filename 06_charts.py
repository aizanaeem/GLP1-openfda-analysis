"""
The Step 6 of our project: make one chart per question with Plotly.
The Dash app (app.py) uses these same functions, so the charts match.
"""
import os
import importlib
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# we chart the answers from our SQL file
sql = importlib.import_module("04_sql_queries")

# one color per drug, used in every chart so it's easy to follow
COLORS = {"SEMAGLUTIDE": "#2E86AB", "TIRZEPATIDE": "#E07A5F",
          "LIRAGLUTIDE": "#81B29A", "DULAGLUTIDE": "#9B8EC4"}
NAMES = {"SEMAGLUTIDE": "Semaglutide (Ozempic)", "TIRZEPATIDE": "Tirzepatide (Mounjaro)",
         "LIRAGLUTIDE": "Liraglutide (Victoza)", "DULAGLUTIDE": "Dulaglutide (Trulicity)"}
STYLE = dict(template="plotly_white", font=dict(size=14), title_font=dict(size=18))


def chart_q1():
    """Q1: how many reports each year, for each drug."""
    df = sql.run_sql("Q1a")
    df["drug_name"] = df["drug"].map(NAMES)
    fig = px.line(df, x="year", y="reports", color="drug_name", markers=True,
                  color_discrete_map={NAMES[d]: c for d, c in COLORS.items()},
                  title="Q1. Side-effect reports per year: tirzepatide took off after 2022")
    fig.update_layout(xaxis_title="Year", yaxis_title="Reports to the FDA",
                      legend_title="", **STYLE)
    return fig


def chart_q2():
    """Q2: share of Ozempic reports where the reason was weight loss, by year."""
    df = sql.run_sql("Q2b")
    fig = px.bar(df, x="year", y="pct_weight_loss", text="pct_weight_loss",
                 color_discrete_sequence=[COLORS["SEMAGLUTIDE"]],
                 title="Q2. Ozempic (a diabetes drug): share of reports used for weight loss")
    fig.update_traces(texttemplate="%{text}%", textposition="outside")
    fig.update_yaxes(range=[0, df["pct_weight_loss"].max() * 1.2])
    fig.update_layout(xaxis_title="Year", yaxis_title="% of reports with a known reason",
                      **STYLE)
    return fig


def chart_q3():
    """Q3: top 10 reactions for semaglutide and tirzepatide, one panel above the other."""
    df = sql.run_sql("Q3b")
    df["reaction"] = df["reaction"].str.capitalize()
    drugs = ["SEMAGLUTIDE", "TIRZEPATIDE"]
    # make_subplots = one picture with 2 small charts, each with its own title
    fig = make_subplots(rows=2, cols=1, vertical_spacing=0.14,
                        subplot_titles=[NAMES[d] for d in drugs])
    for row, drug in enumerate(drugs, start=1):
        part = df[df["drug"] == drug]
        fig.add_trace(go.Bar(x=part["pct_of_reports"], y=part["reaction"], orientation="h",
                             marker_color=COLORS[drug], text=part["pct_of_reports"],
                             texttemplate="%{text}%", textposition="outside"),
                      row=row, col=1)
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="% of the drug's reports", range=[0, df["pct_of_reports"].max() * 1.2])
    fig.update_layout(title="Q3. Top 10 reactions: stomach problems vs dosing mistakes",
                      showlegend=False, height=800, **STYLE)
    return fig


def chart_q4():
    """Q4: which reactions most often lead to a hospital stay."""
    df = sql.run_sql("Q4a").head(10)
    df["reaction"] = df["reaction"].str.capitalize()
    fig = px.bar(df, x="pct_hospitalized", y="reaction", orientation="h",
                 text="pct_hospitalized", color_discrete_sequence=["#C44536"],
                 title="Q4. Reactions that most often lead to a hospital stay")
    fig.update_traces(texttemplate="%{text}%", textposition="outside")
    fig.update_yaxes(autorange="reversed", title="")
    fig.update_xaxes(range=[0, df["pct_hospitalized"].max() * 1.15])
    fig.update_layout(xaxis_title="% of reports with a hospital stay", height=500, **STYLE)
    return fig


def chart_q5():
    """Q5: other drugs in GLP-1 reports, and how often those reports were serious."""
    df = sql.run_sql("Q5")
    base = sql.run_sql("Q5_baseline")["pct_serious"][0]
    df["other_drug"] = df["other_drug"].str.capitalize()
    df = df.sort_values("pct_serious", ascending=False)
    fig = px.bar(df, x="other_drug", y="pct_serious", text="pct_serious",
                 color_discrete_sequence=["#6C757D"],
                 title="Q5. Reports that also list these drugs are serious much more often")
    fig.update_traces(texttemplate="%{text}%", textposition="outside")
    fig.add_hline(y=base, line_dash="dash", line_color="#C44536",
                  annotation_text=f"All GLP-1 reports: {base}%",
                  annotation_position="bottom left", annotation_bgcolor="white")
    fig.update_yaxes(range=[0, max(df["pct_serious"].max(), base) * 1.15])
    fig.update_layout(xaxis_title="Other drug also taken", yaxis_title="% of reports that were serious",
                      **STYLE)
    return fig


ALL_CHARTS = {"Q1": chart_q1, "Q2": chart_q2, "Q3": chart_q3, "Q4": chart_q4, "Q5": chart_q5}

if __name__ == "__main__":
    os.makedirs("charts", exist_ok=True)              # making a folder for the charts
    for name, make in ALL_CHARTS.items():
        make().write_html(f"charts/{name}.html")      # saving each chart as a web page so that we can see it as a big picture 
        print("saved", f"charts/{name}.html")