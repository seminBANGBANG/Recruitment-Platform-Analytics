import unittest
import pandas as pd
from cohort import example, cohort, compare


class CohortTests(unittest.TestCase):
    def test_boundary_and_duplicates(self):
        frame, audit = cohort(*example())
        self.assertEqual(audit, dict(excluded=1, unlinked=1, outside=2, records=16, unique_pairs=15))
        self.assertEqual(frame.set_index("job").people.loc["A4"], 1)
        self.assertEqual(frame.set_index("job").people.loc["A0"], 0)

    def test_cutoff(self):
        jobs, events, end = example()
        jobs.loc[jobs.job == "late", "start"] = end - pd.Timedelta(days=30)
        self.assertEqual(len(cohort(jobs, events, end)[0]), 19)

    def test_invalid(self):
        jobs, events, end = example()
        with self.assertRaises(ValueError):
            cohort(pd.concat([jobs, jobs]), events, end)
        with self.assertRaises(ValueError):
            cohort(jobs, events.assign(person=None), end)
        with self.assertRaises(ValueError):
            cohort(jobs, events, end.tz_localize(None))

    def test_rankings(self):
        frame, _ = cohort(*example())
        table = compare(frame)
        self.assertEqual((table.missing.idxmax(), table.rate.idxmax()), ("A", "B"))
        self.assertEqual(frame.people.clip(upper=2).value_counts().to_dict(), {0: 8, 1: 6, 2: 4})


if __name__ == "__main__":
    unittest.main()
