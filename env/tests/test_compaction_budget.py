"""Performance budget suite - this is what the shipped baseline fails.

Budgets come from the task statement (task.md, "Acceptance budgets"): the
engine may spend at most 8 bytes of device write per byte the caller writes,
and a point read must not have to touch more than 6 tables on average.  The
budgets must also hold as the data set grows - a policy whose cost grows with
the size of the largest level cannot pass the second test for long.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import workload  # noqa: E402

WRITE_AMPLIFICATION_BUDGET = 8.0
READ_AMPLIFICATION_BUDGET = 6.0
WRITES = 10000
SMALL_WRITES = 4000
LARGE_WRITES = 14000


class WriteAmplificationTest(unittest.TestCase):
    def test_write_amplification_within_budget(self):
        store, metrics = workload.measure(writes=WRITES)
        self.assertLessEqual(
            metrics["write_amplification"], WRITE_AMPLIFICATION_BUDGET,
            "write amplification %.2fx exceeds the %.1fx budget "
            "(flush %d B + compaction %d B for %d B of caller writes)"
            % (metrics["write_amplification"], WRITE_AMPLIFICATION_BUDGET,
               metrics["flush_bytes"], metrics["compaction_bytes"],
               metrics["logical_bytes"]))
        self.assertGreater(len(store.items()), 0)

    def test_write_amplification_does_not_grow_with_data(self):
        _, small = workload.measure(writes=SMALL_WRITES)
        _, large = workload.measure(writes=LARGE_WRITES)
        self.assertLessEqual(
            large["write_amplification"], WRITE_AMPLIFICATION_BUDGET,
            "write amplification %.2fx at %d writes exceeds the %.1fx budget"
            % (large["write_amplification"], LARGE_WRITES,
               WRITE_AMPLIFICATION_BUDGET))
        self.assertLessEqual(
            large["write_amplification"], small["write_amplification"] * 1.5 + 0.5,
            "cost grows with data set: %.2fx at %d writes vs %.2fx at %d writes"
            % (large["write_amplification"], LARGE_WRITES,
               small["write_amplification"], SMALL_WRITES))


class ReadAndSpaceTest(unittest.TestCase):
    def test_read_amplification_within_budget(self):
        _, metrics = workload.measure(writes=SMALL_WRITES)
        self.assertLessEqual(
            metrics["read_amplification"], READ_AMPLIFICATION_BUDGET,
            "point read touches %.2f tables on average, budget %.1f"
            % (metrics["read_amplification"], READ_AMPLIFICATION_BUDGET))

    def test_level0_does_not_accumulate(self):
        store, _ = workload.measure(writes=SMALL_WRITES)
        self.assertLessEqual(
            len(store.levels[0]), 8,
            "level 0 holds %d tables; merges are not keeping up" % len(store.levels[0]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
