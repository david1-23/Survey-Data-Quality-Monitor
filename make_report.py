"""Build one self-contained HTML quality report (charts embedded) from survey data."""
import argparse
import base64
import io
import os
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from jinja2 import Environment, FileSystemLoader, select_autoescape

import quality_checks as qc

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

LIMITATIONS = [
    "Flags mark rows for human review. They do not prove error or fraud.",
    "Thresholds (the 15 minute minimum, 40% of the median, 3 x IQR) are examples and should be set for each survey.",
    "Income is skewed, so some flagged outliers may be genuine high earners. Review before removing anything.",
    "Duplicates are found by interview ID only. The same household recorded under two IDs would be missed.",
    "Plausible but invented answers cannot be detected by these checks. GPS, audio audits and back checks would be needed.",
    "If the data is synthetic, findings describe the simulation and not real households.",
]


def fig_to_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def chart_duration(enum_df, cutoff):
    fig, ax = plt.subplots(figsize=(7, 3.6))
    colors = ["#c0392b" if v < cutoff else "#4a6fa5" for v in enum_df["median_duration_min"]]
    ax.bar(enum_df["enumerator_id"], enum_df["median_duration_min"], color=colors)
    ax.axhline(cutoff, color="black", linestyle="--", linewidth=1)
    ax.text(len(enum_df) - 0.5, cutoff + 0.8, f"cutoff {cutoff:.1f} min", ha="right", fontsize=8)
    ax.set_ylabel("Median interview length (min)")
    ax.set_xlabel("Enumerator")
    return fig_to_base64(fig)


def chart_missing(enum_df):
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.bar(enum_df["enumerator_id"], enum_df["share_missing"] * 100, color="#4a6fa5")
    ax.set_ylabel("Missing income (%)")
    ax.set_xlabel("Enumerator")
    return fig_to_base64(fig)


def chart_daily(daily):
    fig, ax = plt.subplots(figsize=(7, 3.6))
    x = [str(d) for d in daily["date"]]
    for col, label in [("duplicates", "Duplicates"), ("short_interviews", "Short interviews"), ("missing_income", "Missing income")]:
        ax.plot(x, daily[col], marker="o", label=label)
    ax.set_ylabel("Flagged rows per day")
    ax.tick_params(axis="x", rotation=45)
    ax.legend(fontsize=8)
    return fig_to_base64(fig)


def build_findings(df):
    """Plain English findings computed from the data, so they never go stale."""
    findings = []
    dfd = qc.add_duration(df)
    overall_median = dfd["duration_min"].median()
    cutoff = qc.duration_cutoff(df)
    enum = qc.enumerator_summary(df)

    for eid, row in enum[enum["median_duration_min"] < cutoff].iterrows():
        findings.append(
            f"Enumerator {eid} has a median interview length of {row['median_duration_min']:.1f} minutes, "
            f"against {overall_median:.1f} minutes across all interviews. "
            f"{int(row['short_interview'])} of their {int(row['interviews'])} interviews fall below the {cutoff:.1f} minute cutoff."
        )

    overall_missing = df["monthly_income_ksh"].isna().mean()
    for eid, row in enum.iterrows():
        if row["share_missing"] > max(0.10, 2 * overall_missing):
            findings.append(
                f"Enumerator {eid} has {row['share_missing'] * 100:.0f}% missing income, "
                f"against {overall_missing * 100:.0f}% overall."
            )

    dups = qc.check_duplicates(df)
    if len(dups):
        findings.append(
            f"{dups['interview_id'].nunique()} interview IDs appear more than once "
            f"({len(dups)} rows in total)."
        )

    outliers = qc.check_outliers(df, "monthly_income_ksh")
    if len(outliers):
        findings.append(
            f"{len(outliers)} income values are extreme (up to KSh {outliers['monthly_income_ksh'].max():,.0f}, "
            f"against a median of KSh {df['monthly_income_ksh'].median():,.0f})."
        )
    if not findings:
        findings.append("No checks were triggered.")
    return findings


def build_context(path):
    df = qc.load(path)
    enum = qc.enumerator_summary(df).reset_index()
    daily = qc.daily_summary(df).reset_index()
    cutoff = qc.duration_cutoff(df)
    cards = [
        {"label": "Interviews (rows)", "value": f"{len(df):,}"},
        {"label": "Duplicate rows", "value": f"{len(qc.check_duplicates(df)):,}"},
        {"label": "Short interviews", "value": f"{len(qc.check_duration(df)):,}"},
        {"label": "Income outliers", "value": f"{len(qc.check_outliers(df, 'monthly_income_ksh')):,}"},
        {"label": "Missing income", "value": f"{df['monthly_income_ksh'].isna().mean() * 100:.1f}%"},
    ]
    charts = [
        {"img": chart_duration(enum, cutoff), "caption": "Median interview length by enumerator. Red bars fall below the cutoff."},
        {"img": chart_missing(enum), "caption": "Share of missing income values by enumerator."},
        {"img": chart_daily(daily), "caption": "Flagged rows per day."},
    ]
    return {
        "generated": date.today().isoformat(),
        "source_file": os.path.basename(path),
        "synthetic": "data_source" in df.columns and df["data_source"].astype(str).str.contains("SYNTHETIC").any(),
        "cards": cards,
        "findings": build_findings(df),
        "charts": charts,
        "enumerator_table": enum.to_html(classes="table", index=False, float_format=lambda v: f"{v:,.2f}"),
        "limitations": LIMITATIONS,
    }


def make_report(path, out_path):
    env = Environment(
        loader=FileSystemLoader(os.path.join(BASE_DIR, "templates")),
        autoescape=select_autoescape(["html", "j2"]),
    )
    html = env.get_template("report.html.j2").render(**build_context(path))
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Wrote report to {out_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default=os.path.join(BASE_DIR, "data", "synthetic_survey.csv"))
    ap.add_argument("--out", default=os.path.join(BASE_DIR, "outputs", "quality_report.html"))
    a = ap.parse_args()
    make_report(a.path, a.out)
