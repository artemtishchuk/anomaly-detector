import unittest
from datetime import datetime, timedelta

import detector as dt

T0 = datetime(2026, 1, 5, 9, 0, 0)


def act(user="u", hour=9, dur=480, ops=400, files=20, failed=1, mb=100.0):
    t_in = T0.replace(hour=hour)
    return dt.UserActivity(user, t_in, t_in + timedelta(minutes=dur), ops, files, failed, mb)


class ParseTests(unittest.TestCase):
    def test_valid(self):
        a = dt.parse_line("ivan;2026-03-16 09:00:00;2026-03-16 17:00:00;300;20;1;85,5")
        self.assertEqual((a.user, a.operations, a.data_mb), ("ivan", 300, 85.5))
        self.assertEqual(a.duration_min, 480)

    def test_invalid(self):
        bad = ["a;b;c", ";2026-03-16 09:00:00;2026-03-16 17:00:00;1;1;1;1",
               "u;2026-03-16 17:00:00;2026-03-16 09:00:00;1;1;1;1",
               "u;2026-03-16 09:00:00;2026-03-16 17:00:00;x;1;1;1",
               "u;2026-03-16 09:00:00;2026-03-16 17:00:00;-5;1;1;1",
               "u;bad;2026-03-16 17:00:00;1;1;1;1"]
        for line in bad:
            with self.assertRaises(ValueError):
                dt.parse_line(line)


class IndicatorTests(unittest.TestCase):
    def test_rates(self):
        a = act(dur=120, ops=240, files=30)
        self.assertEqual((a.ops_per_hour, a.files_per_hour), (120.0, 15.0))

    def test_night(self):
        self.assertTrue(act(hour=3).night_login)
        self.assertFalse(act(hour=9).night_login)


class ScoringTests(unittest.TestCase):
    def group(self, extra):
        return [act(f"u{i}", mb=100 + i) for i in range(12)] + [extra]

    def test_outlier_flagged(self):
        acts = self.group(act("evil", mb=5000.0))
        st = dt.group_stats(acts)
        res = dt.score_user(acts[-1], st, 2.0)
        self.assertTrue(res.anomalous)
        self.assertEqual([k for k, _ in res.flagged], ["data_mb"])

    def test_normal_not_flagged(self):
        acts = self.group(act("ok", mb=105))
        st = dt.group_stats(acts)
        self.assertFalse(dt.score_user(acts[-1], st, 2.0).anomalous)

    def test_night_penalty(self):
        acts = self.group(act("night", hour=2))
        st = dt.group_stats(acts)
        r = dt.score_user(acts[-1], st, 2.0)
        self.assertEqual(r.score, dt.NIGHT_PENALTY)

    def test_zero_variance(self):
        acts = [act(f"u{i}") for i in range(5)]
        st = dt.group_stats(acts)
        self.assertEqual(dt.score_user(acts[0], st, 2.0).score, 0)

    def test_levels(self):
        self.assertEqual([dt.risk_level(s) for s in (0, 1, 5, 15)], ["НОРМА", "НИЗЬКИЙ", "СЕРЕДНІЙ", "ВИСОКИЙ"])


class AnalyzeTests(unittest.TestCase):
    def test_bad_params(self):
        with self.assertRaises(ValueError):
            dt.analyze("data/users.csv", 0)

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            dt.analyze("data/немає.csv")

    def test_sample(self):
        res = dt.analyze("data/users.csv", 2.0)
        top = {r.activity.user for r in res.results if r.anomalous}
        self.assertLessEqual({"admin", "oleh.tkachuk", "iryna.bondar", "taras.melnyk"}, top)
        self.assertEqual(len(res.parse_errors), 2)


if __name__ == "__main__":
    unittest.main()
