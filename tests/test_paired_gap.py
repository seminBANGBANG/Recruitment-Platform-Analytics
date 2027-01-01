import sys
import unittest
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paired_gap import cohort, direction, paired


class TestGap(unittest.TestCase):
    def test_clock_and_zero(self):
        day = pd.Timestamp("2022-03-01")
        posts = pd.DataFrame({"job_uuid": [1,2,3], "company_uuid": [1,1,2],
                              "cdate_kst": day, "job_field": "SW 개발", "career_type_string": "경력"})
        events = pd.DataFrame({"job_uuid": [1,1,2,2], "cdate_kst": day+pd.to_timedelta([0,1,-1,30], unit="D")})
        s = cohort(posts, events, pd.DataFrame({"company_uuid":[1]}))
        self.assertEqual(s.zero.tolist(), [False, True, True])
        self.assertEqual(s.matched.tolist(), [True, True, False])

    def test_firm_weights_and_ineligible(self):
        rows = []
        for firm, size, outcomes in [(1,8,(True, False)), (2,2,(False, True)),
                                      (3,1,(True,False)), (4,4,(True, False))]:
            for group, zero in zip(["경력","신입,경력"],outcomes):
                rows.extend([(firm,group,zero,firm != 4,2022)]*size)
        df = pd.DataFrame(rows, columns=["company_uuid","career_type_string","zero","matched","year"])
        result = paired(df, 2022)
        self.assertEqual(result["n"], 2)
        self.assertEqual(result["mean_pp"], 0)
        self.assertEqual(result["ci95_pp"], [-100,100])

    def test_ties(self):
        self.assertEqual(direction(42,20,13)["positive_pct"], 56.)
        self.assertIsNone(direction(0,0,5)["sign_p"])

    def test_empty(self):
        with self.assertRaises(ValueError):
            direction(0,0,0)
