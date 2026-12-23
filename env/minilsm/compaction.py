"""Compaction policy for minilsm.

This is the shipped baseline.  It keeps every key readable, but its write cost
is several times the agreed budget; the two performance problems are described
in ``task.md`` (section "The defect").  Only this file may be changed.
"""

L0_TRIGGER = 2


def pick(store):
    """Return a compaction plan, or None when nothing needs merging."""
    level0 = store.levels[0]
    if len(level0) < L0_TRIGGER:
        return None

    # whole-level rewrite: every level-1 table, overlapping or not
    sources = [(0, table) for table in reversed(level0)]
    sources += [(1, table) for table in reversed(store.levels[1])]

    # one output table, no target size, deeper levels unused
    return {"sources": sources, "output_level": 1, "target_file_bytes": 0}
