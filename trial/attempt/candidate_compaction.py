"""Compaction policy: overlap-aware merges plus a per-level size budget."""

L0_TRIGGER = 4
TARGET_FILE_BYTES = 32768
LEVEL_BUDGETS = [98304, 983040, 9830400]   # level 1, 2, 3


def _budget(level):
    return LEVEL_BUDGETS[min(level - 1, len(LEVEL_BUDGETS) - 1)]


def pick(store):
    level0 = store.levels[0]
    if len(level0) >= L0_TRIGGER:
        low = min(t.min_key for t in level0)
        high = max(t.max_key for t in level0)
        sources = [(0, t) for t in reversed(level0)]
        sources += [(1, t) for t in reversed(store.levels[1]) if t.overlaps(low, high)]
        return {"sources": sources, "output_level": 1,
                "target_file_bytes": TARGET_FILE_BYTES}
    for level in range(1, len(store.levels) - 1):
        if store.level_bytes(level) <= _budget(level):
            continue
        victim = store.levels[level][0]
        sources = [(level, victim)]
        sources += [(level + 1, t) for t in reversed(store.levels[level + 1])
                    if t.overlaps(victim.min_key, victim.max_key)]
        return {"sources": sources, "output_level": level + 1,
                "target_file_bytes": TARGET_FILE_BYTES}
    return None
