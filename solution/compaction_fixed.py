"""Reference compaction policy for minilsm (CS-22660 reference solution).

R2: only tables overlapping the incoming key range are merged, so a round costs
    about one output table instead of the whole of level 1.
R3: every level above 0 has a size budget (LEVEL_RATIO times the level below),
    so data spreads over several levels instead of piling up in level 1.
R4: output is split by TARGET_FILE_BYTES, which bounds the next round's cost.
"""

L0_TRIGGER = 4
TARGET_FILE_BYTES = 16384
BASE_LEVEL_BYTES = 65536
LEVEL_RATIO = 12


def level_budget(level):
    """Byte budget of ``level`` (level >= 1)."""
    return BASE_LEVEL_BYTES * (LEVEL_RATIO ** (level - 1))


def pick(store):
    """Return the next compaction plan, or None when nothing is over budget."""
    level0 = store.levels[0]

    # R1 + R2: merge a batch of runs, touching only the overlapping part of L1
    if len(level0) >= L0_TRIGGER:
        low = min(table.min_key for table in level0)
        high = max(table.max_key for table in level0)
        sources = [(0, table) for table in reversed(level0)]
        sources += [(1, table) for table in reversed(store.levels[1])
                    if table.overlaps(low, high)]
        return {"sources": sources, "output_level": 1,
                "target_file_bytes": TARGET_FILE_BYTES}

    # R3: push one table down whenever a level exceeds its budget
    for level in range(1, len(store.levels) - 1):
        if store.level_bytes(level) <= level_budget(level):
            continue
        victim = store.levels[level][0]
        sources = [(level, victim)]
        sources += [(level + 1, table) for table in reversed(store.levels[level + 1])
                    if table.overlaps(victim.min_key, victim.max_key)]
        return {"sources": sources, "output_level": level + 1,
                "target_file_bytes": TARGET_FILE_BYTES}

    return None
