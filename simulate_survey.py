import argparse
import os
import numpy as np
import pandas as pd

try:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
    BASE_DIR = os.getcwd()

COUNTIES = ["Nairobi", "Kilifi", "Turkana", "Nakuru", "Garissa"]

def simulate(n = 1500, seed = 42):
    rng=np.random.default_rng(seed)
    enumerators = ["E{:02d}".format(i) for i in range(1, 11)]
    df = pd.DataFrame({
        "interview_id": ["HH{:05d}".format(i) for i in range(1,n + 1)],
        "enumerator_id": rng.choice(enumerators,n),
        "county": rng.choice(COUNTIES,n),
        "date": pd.to_datetime("2027-01-11") + pd.to_timedelta(rng.integers(0,10,n),unit="D"),
        "household_size": rng.integers(1,10,n).astype(float),
        "children_under5": rng.integers(0,4,n).astype(float),
        "monthly_income_ksh": rng.lognormal(mean=9.8, sigma=0.5,size=n).round(0),
    })
    start_minutes = rng.integers(8*60,17*60,n)
    duration = rng.normal(38, 7, n). clip(15,90)
    fast = df["enumerator_id"] == "E07"
    duration[fast] = rng.normal(8,2,fast.sum()).clip(3,14)
    df["start_time"] = df["date"] + pd.to_timedelta(start_minutes,unit="m")
    df["end_time"] = df["start_time"] + pd.to_timedelta(duration,unit="m")

    out_idx = rng.choice(n,12, replace=False)
    df.loc[out_idx, "monthly_income_ksh"] *= 40

    for col in ["household_size", "monthly_income_ksh"]:
        miss = rng.random(n) < 0.03
        miss |= (df["enumerator_id"] == "E03") & (rng.random(n) < 0.25)
        df.loc[miss, col] = np.nan

    dups = df.sample(15, random_state= seed)
    df = pd.concat([df, dups], ignore_index=True)

    df["data_source"] = "SYNTHETIC"
    return df.sample(frac=1, random_state=seed).reset_index(drop=True)

def write(out_path, n=1500, seed=42):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    simulate(n, seed).to_csv(out_path, index=False)
    print(f"Wrote SYNTHETIC to {out_path}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default = 1500,)
    ap.add_argument("--seed", type=int, default = 42,)
    ap.add_argument("--out", default =os.path.join(BASE_DIR, "data", "synthetic_survey.csv"))
    import sys
    args = [] if "ipykernel" in sys.modules else None
    a = ap.parse_args(args)
    import os
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    simulate(a.n, a.seed).to_csv(a.out, index=False)
    print(f"Wrote SYNTHETIC to {a.out}")
