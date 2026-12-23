"""One command: simulate data if missing, run the checks, build the HTML report."""
import argparse
import os

import make_report
import quality_checks
import simulate_survey

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def main(data_path, out_dir):
    if not os.path.exists(data_path):
        simulate_survey.write(data_path)
    quality_checks.run(data_path, out_dir)
    make_report.make_report(data_path, os.path.join(out_dir, "quality_report.html"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default=os.path.join(BASE_DIR, "data", "synthetic_survey.csv"))
    ap.add_argument("--out", default=os.path.join(BASE_DIR, "outputs"))
    a = ap.parse_args()
    main(a.path, a.out)
