"""Second workload shape: uniformly spread keys with heavy overwrite.

The append-mostly workload in ``workload.py`` rewards policies that merge
narrow key ranges.  This module keeps the engine honest for the other half of
real traffic - updates landing all over the key space - so a policy that only
batches level-0 runs without a per-level budget does not pass by accident.
"""
import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from minilsm import LSMTree  # noqa: E402

KEY_SPACE = 2000
RECORDS = 8000
VALUE_SIZE = 64
SEED = 22660
WRITE_AMPLIFICATION_BUDGET = 8.0


def build(records=RECORDS, key_space=KEY_SPACE, seed=SEED):
    rnd = random.Random(seed)
    store = LSMTree()
    expected = {}
    for index in range(records):
        key = "u%06d" % rnd.randrange(key_space)
        value = ("v%05d" % index).ljust(VALUE_SIZE, "x")
        store.put(key, value)
        expected[key] = value
        if index % 200 == 0:
            victim = "u%06d" % rnd.randrange(key_space)
            store.delete(victim)
            expected.pop(victim, None)
    store.flush()
    return store, expected


class MixedWorkloadTest(unittest.TestCase):
    def test_scattered_updates_stay_within_budget(self):
        store, _ = build()
        self.assertLessEqual(
            store.metrics.write_amplification, WRITE_AMPLIFICATION_BUDGET,
            "write amplification %.2fx on a uniformly scattered workload, budget %.1fx"
            % (store.metrics.write_amplification, WRITE_AMPLIFICATION_BUDGET))

    def test_scattered_updates_keep_values_correct(self):
        store, expected = build()
        for key, value in list(expected.items())[:800]:
            self.assertEqual(store.get(key), value, "wrong value for %s" % key)


if __name__ == "__main__":
    unittest.main(verbosity=2)
