"""Deterministic synthetic workload - no production data, no random seed drift.

Shape: an append-mostly ingest (monotonically increasing keys) with a small
local overwrite/delete window, which is the access pattern LSM engines are
supposed to be good at.  Keys and values are generated here, so the workload
contains no customer data of any kind.

The same sequence is used by the correctness suite and by the performance
budget suite, so a change in metrics can only come from the engine.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from minilsm import LSMTree  # noqa: E402

VALUE_SIZE = 64
DELETE_EVERY = 25
OVERWRITE_EVERY = 7


def key_for(index):
    return "k%07d" % index


def value_for(index):
    return ("v%05d" % index).ljust(VALUE_SIZE, "x")


def run_workload(store, writes=10000):
    for index in range(writes):
        store.put(key_for(index), value_for(index))
        if index % OVERWRITE_EVERY == 0 and index > 3:
            store.put(key_for(index - 3), value_for(index))        # local overwrite
        if index % DELETE_EVERY == 0 and index > 100:
            store.delete(key_for(index - 50 - (index % 40)))       # local delete
    store.flush()
    return store


def expected_state(writes=10000):
    """Independent model of what the engine must return afterwards."""
    state = {}
    for index in range(writes):
        state[key_for(index)] = value_for(index)
        if index % OVERWRITE_EVERY == 0 and index > 3:
            state[key_for(index - 3)] = value_for(index)
        if index % DELETE_EVERY == 0 and index > 100:
            state.pop(key_for(index - 50 - (index % 40)), None)
    return state


def fresh_store(data_dir=None, **kwargs):
    return LSMTree(data_dir=data_dir, **kwargs)


def measure(writes=10000):
    store = run_workload(fresh_store(), writes=writes)
    store.metrics.reset_reads()
    for index in range(writes):
        store.get(key_for(index))
    return store, store.metrics.as_dict()


if __name__ == "__main__":
    store, metrics = measure()
    for name, value in metrics.items():
        print("%-22s %s" % (name, value))
    print("%-22s %s" % ("level_bytes", [store.level_bytes(i) for i in range(5)]))
    print("%-22s %s" % ("live_keys", len(store.items())))
