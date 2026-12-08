import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DoorReplayTests(unittest.TestCase):
    def call(self, plan, strict=False):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "plan.json"
            source.write_text(json.dumps(plan), encoding="utf-8")
            before = source.read_bytes()
            result = subprocess.run(
                [sys.executable, str(ROOT / "replay.py"), str(source)] +
                (["--strict"] if strict else []), text=True, capture_output=True)
            self.assertEqual(source.read_bytes(), before)
            return result

    def test_concert(self):
        plan = json.loads((ROOT / "examples/concert.json").read_text())
        result = self.call(plan, strict=True)
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual([report[k] for k in ("arrived", "served", "peak_waiting",
                                              "served_within_target", "served_max_wait")],
                         [33, 33, 17, 18, 2])

    def test_closed_and_exact_target(self):
        plan = {"minutes": 3, "target_wait": 1,
                "arrivals": [{"minute": 0, "people": 2}, {"minute": 1, "people": 1}],
                "lanes": [{"name": "gate", "per_minute": 2, "open": [[1, 3]]}]}
        result = self.call(plan, strict=True)
        self.assertEqual(result.returncode, 0)
        report = json.loads(result.stdout)
        self.assertEqual([t["waiting"] for t in report["timeline"]], [2, 1, 0])
        self.assertEqual(report["served_within_target"], 3)

    def test_unsupported_overlap(self):
        plan = {"minutes": 3, "target_wait": 1, "arrivals": [],
                "lanes": [{"name": "gate", "per_minute": 2, "open": [[1, 3], [0, 2]]}]}
        result = self.call(plan)
        self.assertEqual(result.returncode, 2)
        self.assertIn("overlapping intervals", result.stderr)

    def test_queue_remains(self):
        plan = {"minutes": 2, "target_wait": 1,
                "arrivals": [{"minute": 0, "people": 1}, {"minute": 1, "people": 2}],
                "lanes": []}
        result = self.call(plan, strict=True)
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["waiting_at_end"], 3)
        self.assertEqual(report["waiting_over_target_at_end"], 1)
        self.assertIsNone(report["served_max_wait"])

    def test_boolean_is_not_a_count(self):
        result = self.call({"minutes": True, "target_wait": 1, "arrivals": [], "lanes": []})
        self.assertEqual(result.returncode, 2)

    def test_seeded_replays_agree_with_per_person_fifo(self):
        rng = random.Random(421)
        for case in range(15):
            counts = [rng.randrange(7) for _ in range(6)]
            rate = rng.randrange(1, 6)
            start = rng.randrange(3)
            end = rng.randrange(4, 7)
            target = rng.randrange(4)
            plan = {"minutes": 6, "target_wait": target,
                    "arrivals": [{"minute": t, "people": count}
                                 for t, count in enumerate(counts) if count],
                    "lanes": [{"name": "gate", "per_minute": rate, "open": [[start, end]]}]}
            result = self.call(plan)
            self.assertEqual(result.returncode, 0, (case, result.stderr))
            report = json.loads(result.stdout)
            waiting, waits, timeline = [], [], []
            for t, count in enumerate(counts):
                waiting += [t] * count
                if start <= t < end:
                    waits += [t - entry for entry in waiting[:rate]]
                    waiting = waiting[rate:]
                timeline.append(len(waiting))
            self.assertEqual(report["served"], len(waits))
            self.assertEqual(report["served_within_target"], sum(w <= target for w in waits))
            self.assertEqual([t["waiting"] for t in report["timeline"]], timeline)
            self.assertEqual(report["waiting_at_end"], len(waiting))


if __name__ == "__main__":
    unittest.main()
