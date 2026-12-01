"""Tests for the presentation page's data (no estimation, committed files only)."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))
import presentation as pr  # noqa: E402


@unittest.skipUnless((ROOT / "outputs" / "q2_2026_cohort.csv").exists(), "cohort file not present")
class PresentationDataTest(unittest.TestCase):
    def test_base_sample_matches_the_analysis(self):
        self.assertEqual(len(pr.base_sample()), 336)  # runs 20-22 base sample

    def test_lead_frames_keep_every_event_and_label_every_score(self):
        for model in pr.LEAD_MODELS:
            frame = pr.lead_frame(model)
            self.assertEqual(len(frame), 336)
            self.assertFalse(frame["pushback"].isna().any())
            self.assertFalse(frame["reaction"].isna().any())

    def test_regression_table_lists_every_coefficient_once(self):
        coefs, runs = pr.load_runs()
        listed = [v for _, variables in pr.BLOCKS for v, _ in variables]
        self.assertEqual(sorted(listed), sorted(coefs.loc[coefs["run"] == 3, "variable"]))
        table = pr.regression_html(coefs, runs)
        self.assertEqual(table.count("<tr class=\"se\">"), 15)  # one SE row per variable
        self.assertIn("304", table)

    def test_significant_list_uses_full_model_p_values(self):
        coefs, _ = pr.load_runs()
        five = pr.significant_in_full_model(coefs, 0.05)
        full = coefs[coefs["run"] == 3]
        self.assertEqual(len(five), int((full["p_value"] < 0.05).sum()))

    def test_stars(self):
        self.assertEqual([pr.stars(p) for p in (0.005, 0.03, 0.07, 0.2)], ["***", "**", "*", ""])

    def test_penalized_runs_reproduce_ols(self):
        penalized, (_, runs) = pr.load_penalized(), pr.load_runs()
        ols = penalized[penalized["estimator"] == "ols"].sort_values("run")["out_of_sample_r2"].to_numpy()
        for mine, original in zip(ols, runs["out_of_sample_r2"]):
            self.assertAlmostEqual(mine, original, places=10)


if __name__ == "__main__":
    unittest.main()
