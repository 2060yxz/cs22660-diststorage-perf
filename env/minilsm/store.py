"""The storage engine: write path, read path, merge machinery, manifest.

Stable API (the task taker must not change these signatures):

    LSMTree(data_dir=None, memtable_budget=...)
    store.put(key, value)      -> None
    store.delete(key)          -> None
    store.get(key)             -> value | None
    store.items()              -> sorted [(key, value)] of live keys
    store.flush()              -> forces a memtable flush
    store.save() / LSMTree loads from data_dir on construction
    store.metrics              -> Metrics

The *only* pluggable piece is ``compaction.pick(store)`` in compaction.py.
A compaction plan is a dict::

    {"sources": [(level, SSTable), ...],   # newest data first
     "output_level": int,
     "target_file_bytes": int}             # 0/None => one single output file

``sources`` must be ordered newest-to-oldest; the merge keeps the first
occurrence of every key.
"""
import json
import os

from . import compaction
from .metrics import Metrics
from .sstable import ENTRY_OVERHEAD, MISS, SSTable

MEMTABLE_BUDGET = 4096
NUM_LEVELS = 5
MAX_COMPACTION_ROUNDS = 10000


def _entry_bytes(key, value):
    return len(key) + ENTRY_OVERHEAD + (0 if value is None else len(value))


def _merge(entry_lists):
    """Merge newest-first entry lists, keeping the newest value per key."""
    latest = {}
    for entries in entry_lists:
        for key, value in entries:
            if key not in latest:
                latest[key] = value
    return sorted(latest.items())


def _split(entries, target_bytes):
    if not entries:
        return []
    if not target_bytes:
        return [entries]
    chunks, current, size = [], [], 0
    for key, value in entries:
        weight = _entry_bytes(key, value)
        if current and size + weight > target_bytes:
            chunks.append(current)
            current, size = [], 0
        current.append((key, value))
        size += weight
    if current:
        chunks.append(current)
    return chunks


class LSMTree:
    def __init__(self, data_dir=None, memtable_budget=MEMTABLE_BUDGET):
        self.data_dir = data_dir
        self.memtable_budget = memtable_budget
        self.memtable = {}
        self.levels = [[] for _ in range(NUM_LEVELS)]
        self.metrics = Metrics()
        self._next_number = 0
        if data_dir and os.path.exists(os.path.join(data_dir, "MANIFEST.json")):
            self._load()

    # ------------------------------------------------------------------
    # write path
    # ------------------------------------------------------------------
    def put(self, key, value):
        if value is None:
            raise ValueError("put() needs a value; use delete() for tombstones")
        self._write(key, value)

    def delete(self, key):
        self._write(key, None)

    def _write(self, key, value):
        self.metrics.logical_bytes += _entry_bytes(key, value)
        self.memtable[key] = value
        if self._memtable_bytes() >= self.memtable_budget:
            self.flush()
        self._compact_until_stable()

    def _memtable_bytes(self):
        total = 0
        for key, value in self.memtable.items():
            total += _entry_bytes(key, value)
        return total

    def flush(self):
        if not self.memtable:
            return
        table = self._new_table(sorted(self.memtable.items()))
        self.levels[0].append(table)
        self.metrics.flush_bytes += table.nbytes
        self.memtable = {}

    def _new_table(self, entries):
        table = SSTable(entries, self._next_number)
        self._next_number += 1
        return table

    # ------------------------------------------------------------------
    # read path
    # ------------------------------------------------------------------
    def get(self, key):
        self.metrics.reads += 1
        if key in self.memtable:
            return self.memtable[key]
        for table in reversed(self.levels[0]):
            self.metrics.read_files += 1
            hit = table.get(key)
            if hit is not MISS:
                return hit
        for level in range(1, NUM_LEVELS):
            for table in self.levels[level]:
                if not table.overlaps(key, key):
                    continue
                self.metrics.read_files += 1
                hit = table.get(key)
                if hit is not MISS:
                    return hit
        return None

    def items(self):
        """All live keys, newest-wins, tombstones removed."""
        merged = _merge([list(self.memtable.items())]
                        + [t.entries for t in reversed(self.levels[0])]
                        + [[e for t in self.levels[level] for e in t.entries]
                           for level in range(1, NUM_LEVELS)])
        return [(k, v) for k, v in merged if v is not None]

    def level_bytes(self, level):
        return sum(table.nbytes for table in self.levels[level])

    # ------------------------------------------------------------------
    # compaction driver
    # ------------------------------------------------------------------
    def _compact_until_stable(self):
        for _ in range(MAX_COMPACTION_ROUNDS):
            plan = compaction.pick(self)
            if not plan:
                return
            self._apply(plan)
        raise RuntimeError("compaction did not converge")

    def _apply(self, plan):
        sources = list(plan["sources"])
        output_level = int(plan["output_level"])
        target = int(plan.get("target_file_bytes") or 0)

        merged = _merge([table.entries for _, table in sources])
        drop_tombstones = output_level >= NUM_LEVELS - 1
        if drop_tombstones:
            merged = [(k, v) for k, v in merged if v is not None]

        for level, table in sources:
            try:
                self.levels[level].remove(table)
            except ValueError:  # pragma: no cover - defensive
                raise ValueError("compaction plan lists a table twice")

        for chunk in _split(merged, target):
            table = self._new_table(chunk)
            self.levels[output_level].append(table)
            self.metrics.compaction_bytes += table.nbytes
        self.levels[output_level].sort(key=lambda t: t.min_key)
        self.metrics.compactions += 1

    # ------------------------------------------------------------------
    # manifest (used by the crash-safety test)
    # ------------------------------------------------------------------
    def save(self):
        if not self.data_dir:
            raise ValueError("save() needs data_dir")
        os.makedirs(self.data_dir, exist_ok=True)
        blob = {
            "next_number": self._next_number,
            "memtable": [[k, v] for k, v in sorted(self.memtable.items())],
            "levels": [[t.to_json() for t in level] for level in self.levels],
        }
        tmp = os.path.join(self.data_dir, "MANIFEST.json.tmp")
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(blob, handle)
        os.replace(tmp, os.path.join(self.data_dir, "MANIFEST.json"))

    def _load(self):
        with open(os.path.join(self.data_dir, "MANIFEST.json"), encoding="utf-8") as handle:
            blob = json.load(handle)
        self._next_number = blob["next_number"]
        self.memtable = {k: v for k, v in blob["memtable"]}
        self.levels = [[SSTable.from_json(t) for t in level] for level in blob["levels"]]
