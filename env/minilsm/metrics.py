"""Counters used by the performance budget tests."""


class Metrics:
    def __init__(self):
        self.logical_bytes = 0      # bytes handed to put()/delete() by the caller
        self.flush_bytes = 0        # bytes written by memtable flushes
        self.compaction_bytes = 0   # bytes rewritten by compaction
        self.compactions = 0        # number of compaction rounds
        self.read_files = 0         # SSTables probed by get()
        self.reads = 0              # get() calls

    # ---- derived ------------------------------------------------------
    @property
    def physical_bytes(self):
        return self.flush_bytes + self.compaction_bytes

    @property
    def write_amplification(self):
        if not self.logical_bytes:
            return 0.0
        return self.physical_bytes / float(self.logical_bytes)

    @property
    def read_amplification(self):
        if not self.reads:
            return 0.0
        return self.read_files / float(self.reads)

    def as_dict(self):
        return {
            "logical_bytes": self.logical_bytes,
            "flush_bytes": self.flush_bytes,
            "compaction_bytes": self.compaction_bytes,
            "compactions": self.compactions,
            "write_amplification": round(self.write_amplification, 4),
            "read_amplification": round(self.read_amplification, 4),
            "reads": self.reads,
        }

    def reset_reads(self):
        self.read_files = 0
        self.reads = 0
