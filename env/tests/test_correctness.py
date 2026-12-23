"""Correctness suite - must pass before and after the fix (Blocking B2)."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from minilsm import LSMTree  # noqa: E402
import workload  # noqa: E402


class BasicSemanticsTest(unittest.TestCase):
    def test_put_get_roundtrip(self):
        store = LSMTree()
        store.put("alpha", "1")
        store.put("beta", "2")
        self.assertEqual(store.get("alpha"), "1")
        self.assertEqual(store.get("beta"), "2")

    def test_missing_key_returns_none(self):
        store = LSMTree()
        store.put("alpha", "1")
        self.assertIsNone(store.get("nope"))

    def test_overwrite_returns_latest_value(self):
        store = LSMTree()
        for round_no in range(5):
            store.put("hot", "v%d" % round_no)
            store.flush()
        self.assertEqual(store.get("hot"), "v4")

    def test_delete_hides_key(self):
        store = LSMTree()
        store.put("gone", "1")
        store.delete("gone")
        self.assertIsNone(store.get("gone"))
        self.assertNotIn("gone", [k for k, _ in store.items()])

    def test_items_sorted_without_tombstones(self):
        store = LSMTree()
        for key in ("c", "a", "d", "b"):
            store.put(key, key.upper())
        store.delete("d")
        self.assertEqual([k for k, _ in store.items()], ["a", "b", "c"])


class DurabilityTest(unittest.TestCase):
    def test_reopen_after_flush_keeps_values(self):
        with tempfile.TemporaryDirectory() as folder:
            store = LSMTree(data_dir=folder)
            for index in range(300):
                store.put("k%04d" % index, "v%d" % index)
            for index in range(0, 300, 7):
                store.delete("k%04d" % index)
            store.flush()
            store.save()

            reopened = LSMTree(data_dir=folder)
            self.assertEqual(reopened.get("k%04d" % 1), "v1")
            self.assertIsNone(reopened.get("k0000"))
            self.assertEqual(len(reopened.items()), len(store.items()))


class WorkloadVisibilityTest(unittest.TestCase):
    def test_every_live_key_readable_after_workload(self):
        store = workload.run_workload(LSMTree(), writes=3000)
        expected = workload.expected_state(3000)
        self.assertEqual(len(store.items()), len(expected))
        for key, value in expected.items():
            self.assertEqual(store.get(key), value, "wrong value for %s" % key)

    def test_deleted_keys_are_gone_after_workload(self):
        store = workload.run_workload(LSMTree(), writes=3000)
        expected = workload.expected_state(3000)
        for index in range(0, 3000, 97):
            key = workload.key_for(index - 50 - (index % 40))
            if index % workload.DELETE_EVERY == 0 and index > 100:
                self.assertNotIn(key, expected)
                self.assertIsNone(store.get(key))


if __name__ == "__main__":
    unittest.main(verbosity=2)
