import unittest
import numpy as np
import pandas as pd
from cohort import example, cohort, compare, draw_company_rates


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


    def test_bootstrap_denominators(self):
        frame, _ = cohort(*example())
        group = frame.loc[frame.field.eq("A")].copy()
        group["company"] = np.arange(8) % 4
        group["career"] = np.where(group.index.isin([0, 1, 2, 4]), "경력", "신입,경력")
        group["has_first_application"] = group.people.ge(1)
        group["has_2plus_applicants"] = group.people.ge(2)
        samples = draw_company_rates(group)
        gaps = 100 * (samples[:, 0] - samples[:, 1])
        np.testing.assert_array_equal(np.isfinite(gaps).sum(axis=0), [1985, 1389, 1985])
        np.testing.assert_allclose(np.nanquantile(gaps[:, 0], [.025, .975]), [-100, 0])
        self.assertTrue(np.any((samples[:, 0, 0] == 0) & np.isnan(samples[:, 0, 1])))
        self.assertTrue(np.isnan(draw_company_rates(group[group.career == "경력"], 1)[0, 1]).all())


if __name__ == "__main__":
    unittest.main()
