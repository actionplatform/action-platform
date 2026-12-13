import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "ci" / "shard.py"
spec = importlib.util.spec_from_file_location("ci_shard", SCRIPT)
shard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shard)

JUNIT = """<?xml version="1.0"?>
<testsuites><testsuite>
<testcase classname="tests.services.test_a.AlphaTest" name="one" time="1.5"/>
<testcase classname="tests.services.test_a.AlphaTest" name="two" time="2.5"/>
<testcase classname="tests.test_b" name="three" time="3"/>
<testcase classname="conftest" name="odd" time="9"/>
</testsuite></testsuites>
"""


class PlanTest(unittest.TestCase):
    def test_without_durations_it_is_round_robin_over_sorted_names(self):
        files = ["c.py", "a.py", "d.py", "b.py", "e.py"]

        self.assertEqual(
            shard.plan(files, 2), [["a.py", "c.py", "e.py"], ["b.py", "d.py"]]
        )

    def test_every_file_lands_in_exactly_one_shard(self):
        files = [f"t{index}.py" for index in range(23)]
        durations = {name: float(index % 7 + 1) for index, name in enumerate(files)}

        groups = shard.plan(files, 4, durations)

        self.assertEqual(sorted(sum(groups, [])), sorted(files))

    def test_shards_are_balanced_by_time_not_by_count(self):
        durations = {
            "big.py": 100.0,
            "a.py": 10.0,
            "b.py": 10.0,
            "c.py": 10.0,
            "d.py": 10.0,
        }

        groups = shard.plan(list(durations), 2, durations)
        loads = sorted(sum(durations[name] for name in group) for group in groups)

        self.assertEqual(loads, [40.0, 100.0])
        self.assertEqual([len(group) for group in groups if "big.py" in group], [1])

    def test_the_plan_is_deterministic(self):
        durations = {f"t{index}.py": 5.0 for index in range(9)}
        files = list(reversed(list(durations)))

        self.assertEqual(
            shard.plan(files, 3, durations), shard.plan(sorted(files), 3, durations)
        )

    def test_a_file_without_duration_weighs_the_median(self):
        durations = {"a.py": 4.0, "b.py": 6.0}

        weights = shard.weights(["a.py", "b.py", "new.py"], durations)

        self.assertEqual(weights["new.py"], 5.0)

    def test_more_shards_than_files_leaves_empty_shards(self):
        groups = shard.plan(["a.py", "b.py"], 4, {"a.py": 1.0, "b.py": 1.0})

        self.assertEqual(sorted(len(group) for group in groups), [0, 0, 1, 1])

    def test_duplicates_are_planned_once(self):
        groups = shard.plan(["a.py", "a.py", "b.py"], 2)

        self.assertEqual(sorted(sum(groups, [])), ["a.py", "b.py"])


class RecordTest(unittest.TestCase):
    def test_module_file_follows_the_classname(self):
        self.assertEqual(
            shard.module_file("tests.services.test_a.AlphaTest"),
            "tests/services/test_a.py",
        )
        self.assertEqual(shard.module_file("tests.test_b"), "tests/test_b.py")
        self.assertIsNone(shard.module_file("conftest"))

    def test_junit_times_add_up_per_file(self):
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "report.xml"
            report.write_text(JUNIT, encoding="utf-8")

            self.assertEqual(
                shard.junit_durations(report),
                {"tests/services/test_a.py": 4.0, "tests/test_b.py": 3.0},
            )

    def test_merge_smooths_known_files_and_keeps_the_rest(self):
        merged = shard.merge(
            {"a.py": 10.0, "old.py": 7.0}, {"a.py": 20.0, "new.py": 2.0}
        )

        self.assertEqual(merged, {"a.py": 15.0, "old.py": 7.0, "new.py": 2.0})

    def test_the_command_line_round_trips_a_durations_file(self):
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "report.xml"
            durations = Path(folder) / "durations.json"
            report.write_text(JUNIT, encoding="utf-8")

            shard.main(
                ["record", "--junit", str(report), "--durations", str(durations)]
            )

            self.assertEqual(
                json.loads(durations.read_text(encoding="utf-8")),
                {"tests/services/test_a.py": 4.0, "tests/test_b.py": 3.0},
            )

    def test_a_missing_durations_file_means_no_durations(self):
        self.assertEqual(shard.load("/nonexistent/durations.json"), {})
        self.assertEqual(shard.load(None), {})
