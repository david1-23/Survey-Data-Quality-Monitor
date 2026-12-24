import pandas as pd
import quality_checks as qc


def make(rows):
    return pd.DataFrame(rows)

def test_duplicates_found():
    df = make({"interview_id": ["A", "B", "B", "C"]})
    assert set(qc.check_duplicates(df, "interview_id")["interview_id"]) == {"B"}

def test_missing_share():
     df = make({"household_size": [1, None, 3, None], "monthly_income_ksh": [1,2,3,4]})
     out = qc.check_missing(df).set_index("column")["share_missing"]
     assert out ["household_size"] == 0.5 and out ["monthly_income_ksh"] == 0

def test_outliers_flagged():
     df = make({"monthly_income_ksh": [100, 110, 105, 95, 102, 108, 5000]})
     assert qc.check_outliers(df, "monthly_income_ksh")["monthly_income_ksh"].tolist() == [5000]

def test_short_interview_flagged():
     t0 = pd.Timestamp("2027 - 01 -11 09:00")
     df = make({
         "interview_id": ["A", "B", "C"],
         "start_time": [t0, t0, t0],
         "end_time": [t0 + pd.Timedelta(minutes=m) for m in (40, 42, 6)],
     })
     assert qc.check_duration(df)["interview_id"].tolist() == ["C"]



def test_enumerator_summary_orders_by_duration():
    t0 = pd.Timestamp("2027-01-11 09:00")
    df = make({
        "interview_id": ["A", "B", "C", "D"],
        "enumerator_id": ["E1", "E1", "E2", "E2"],
        "start_time": [t0] * 4,
        "end_time": [t0 + pd.Timedelta(minutes=m) for m in (40, 42, 6, 8)],
        "monthly_income_ksh": [100, 200, 150, 120],
    })
    out = qc.enumerator_summary(df)
    assert out.index[0] == "E2"   # E2 has the shortest median duration, so it sorts first
