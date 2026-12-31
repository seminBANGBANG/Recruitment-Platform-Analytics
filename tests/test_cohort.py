import unittest

import numpy as np
import pandas as pd

from src.cohort import draw_company_rates, example, posting_funnel


class CohortTests(unittest.TestCase):
    def setUp(self):
        self.job, self.app, self.last_app = example()

    def test_boundary_and_duplicates(self):
        funnel = posting_funnel(self.job, self.app, self.last_app).set_index('job_uuid')
        self.assertEqual(len(funnel), 18)
        self.assertEqual(funnel['application_records_30d'].sum(), 16)
        self.assertEqual(funnel['unique_applicants_30d'].sum(), 15)
        self.assertEqual(funnel.loc['A4', 'unique_applicants_30d'], 1)
        self.assertEqual(funnel.loc['A0', 'unique_applicants_30d'], 0)

    def test_observation_end_is_inclusive(self):
        late = self.job['job_uuid'].eq('late')
        self.job.loc[late, 'cdate_kst'] = self.last_app - pd.Timedelta(days=30)
        self.assertEqual(len(posting_funnel(self.job, self.app, self.last_app)), 19)

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            posting_funnel(pd.concat([self.job, self.job]), self.app, self.last_app)
        with self.assertRaises(ValueError):
            posting_funnel(self.job, self.app.assign(user_uuid=None), self.last_app)
        with self.assertRaises(ValueError):
            posting_funnel(self.job, self.app, self.last_app.tz_localize(None))

    def test_count_and_rate_point_to_different_fields(self):
        funnel = posting_funnel(self.job, self.app, self.last_app)
        zero = (~funnel['has_first_application']).groupby(funnel['job_field']).agg(['sum', 'mean'])
        self.assertEqual((zero['sum'].idxmax(), zero['mean'].idxmax()), ('A', 'B'))
        self.assertEqual(funnel['unique_applicants_30d'].clip(upper=2).value_counts().to_dict(), {0: 8, 1: 6, 2: 4})

    def test_bootstrap_excludes_undefined_rates_per_metric(self):
        funnel = posting_funnel(self.job, self.app, self.last_app)
        group = funnel[funnel['job_field'].eq('A')]
        samples = draw_company_rates(group)
        gaps = 100 * (samples[:, 0] - samples[:, 1])
        np.testing.assert_array_equal(np.isfinite(gaps).sum(axis=0), [1985, 1389, 1985])
        np.testing.assert_allclose(np.nanquantile(gaps[:, 0], [.025, .975]), [-100, 0])
        only_career = group[group['career_type_string'].eq('경력')]
        self.assertTrue(np.isnan(draw_company_rates(only_career, 1)[0, 1]).all())


if __name__ == '__main__':
    unittest.main()
