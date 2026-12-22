import argparse
import os
import pandas as pd

try:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
    BASE_DIR = os.getcwd()

NUMERIC_COLS = ["household_size", "monthly_income_ksh"]

def load(path):
    return pd.read_csv(path, parse_dates=["date", "start_time","end_time"])

def add_duration(df):
    df = df.copy()
    df["duration_min"] =(df["end_time"]-
df["start_time"]).dt.total_seconds()/60
    return df

def check_duplicates(df, id_col ="interview_id"):
    """Rows whose interview ID appears more than once"""
    return df[df.duplicated(id_col, keep=False)].sort_values(id_col)

def check_missing(df,cols=NUMERIC_COLS):
    """Share of missing values in each column"""
    out = df[cols].isna().mean().rename("share_missing").reset_index()
    return out.rename(columns={"index":"column"})
def check_outliers(df, col, k=3.0):
    """Flag values beyond k * IQR from the quartiles (robust to extreme values)"""
    q1,q3 =df[col].quantile([0.25,0.75])
    iqr = q3 - q1
    low, high = q1 - k*iqr, q3 + k*iqr
    return df [(df[col] < low) | (df[col] > high)]
def check_duration(df, min_minutes=15, share_of_median=0.4):
    """Flag interviews that are very short, in absolute terms or against the median"""
    df = add_duration(df)
    cut_off = max(min_minutes, share_of_median * df["duration_min"].median())
    return df[df["duration_min"] < cut_off]

def enumerator_summary(df):
    """Compare enumerators on interview count, duration, missingness and flags."""
    df = add_duration(df)
    flagged_short = set(check_duration(df).index)
    g = df.groupby("enumerator_id")
    out = g.agg(
        interviews=("interview_id", "count"),
        median_duration_min=("duration_min", "median"),
        share_missing=("monthly_income_ksh", lambda s: s.isna().mean()),
        mean_income= ("monthly_income_ksh", "mean"),
    )
    out["short_interview"] = pd.Series(df.index.isin(flagged_short),
index=df.index).groupby(df["enumerator_id"]).sum()
    return out.round(2).sort_values("median_duration_min")

def daily_summary(df):
    """Per day:interviews, duplicates, short interviews, missing income."""
    df = add_duration(df)
    short = df.index.isin(check_duration(df).index)
    dup = df.duplicated("interview_id", keep="first")
    d = pd.DataFrame({
        "date":df["date"].dt.date,
        "dup": dup,
        "short": short,
        "missing_income": df["monthly_income_ksh"].isna(),
    })
    return d.groupby("date").agg(
        interviews=("dup", "size"), duplicates=("dup", "sum"),
        short_interviews=("short", "sum"), missing_income=("missing_income", "sum"),
    )
def run (path, out_dir):
    df = load(path)
    os.makedirs(out_dir, exist_ok=True)
    results = {
      "duplicates": check_duplicates(df),
      "missing": check_missing(df),
      "income_outliers": check_outliers(df, "monthly_income_ksh"),
      "short_interviews" : check_duration(df),
      "enumerators" : enumerator_summary(df).reset_index(),
      "daily_summary": daily_summary(df).reset_index(),
    }
    for name, table in results.items():
        table.to_csv(os.path.join(out_dir, f"{name}.csv"), index=False)
        print(f"{name}: {len(table)} rows")
    return results

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default=os.path.join(BASE_DIR, "data", "synthetic_survey.csv"))
    ap.add_argument("--out", default=os.path.join(BASE_DIR, "outputs"))
    # Passing an empty list to parse_args prevents it from consuming the kernel's internal flags.
    import sys
    args = [] if "ipykernel" in sys.modules else None
    a = ap.parse_args(args)
    run(a.path, a.out)


import os
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# Load the dataset
data_path = os.path.join(BASE_DIR, "data", "synthetic_survey.csv")
df = pd.read_csv(data_path)

# Create the histogram
plt.figure(figsize=(10, 6))
sns.histplot(data=df, x="monthly_income_ksh", bins=50, kde=True, color="skyblue")
plt.title("Distribution of Monthly Income (KSh)")
plt.xlabel("Monthly Income (KSh)")
plt.ylabel("Count")
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.show()
