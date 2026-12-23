"""Immutable sorted table.  Tombstones are stored as ``None`` values.

Byte accounting is deliberately explicit: every entry costs
``len(key) + len(value) + ENTRY_OVERHEAD`` and every file costs
``FILE_OVERHEAD``.  The compaction budget tests depend on these numbers.
"""

ENTRY_OVERHEAD = 8
FILE_OVERHEAD = 32

#: sentinel: key not present in this table (``None`` is a tombstone, not a miss)
MISS = object()


class SSTable:
    __slots__ = ("entries", "number", "nbytes")

    def __init__(self, entries, number):
        self.entries = list(entries)
        self.number = number
        # cached on purpose: level size accounting runs after every write
        total = FILE_OVERHEAD
        for key, value in self.entries:
            total += len(key) + ENTRY_OVERHEAD
            if value is not None:
                total += len(value)
        self.nbytes = total

    # ---- bounds -------------------------------------------------------
    @property
    def min_key(self):
        return self.entries[0][0]

    @property
    def max_key(self):
        return self.entries[-1][0]

    def overlaps(self, lo, hi):
        return not (self.max_key < lo or self.min_key > hi)

    # ---- lookup -------------------------------------------------------
    def get(self, key):
        lo, hi = 0, len(self.entries) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            probe = self.entries[mid][0]
            if probe == key:
                return self.entries[mid][1]
            if probe < key:
                lo = mid + 1
            else:
                hi = mid - 1
        return MISS

    # ---- serialisation ------------------------------------------------
    def to_json(self):
        return {"number": self.number, "entries": [[k, v] for k, v in self.entries]}

    @classmethod
    def from_json(cls, blob):
        return cls([(k, v) for k, v in blob["entries"]], blob["number"])

    def __repr__(self):  # pragma: no cover - debugging aid
        return "SSTable(#%d, %d entries, %d B, %s..%s)" % (
            self.number, len(self.entries), self.nbytes, self.min_key, self.max_key)
