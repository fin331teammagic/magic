"""Tests for the dashboard's Presentation tab data (no estimation, committed files only)."""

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


if __name__ == "__main__":
    unittest.main()
