# CS-22660 — LSM compaction write amplification (Performance Optimization)

**Domain:** distributed storage · **Type:** performance optimization · **Level:** expert
**Environment:** Python 3.10+ standard library only, single machine, no external services.

---

## 1. Task (what the buyer gets)

`minilsm` is a small but real log-structured merge tree: memtable → level-0
tables → level 1..4, tombstones, a crash-safe manifest, point reads and a
sorted scan. The engine is correct but its **write amplification** is several
times the agreed budget: ingesting 1 MB from the caller makes the device write
tens of MB. The job is to bring the engine back inside budget **without
touching anything but the compaction policy**.

Deliverable of the task taker: an edited `env/minilsm/compaction.py` that

* satisfies every budget in section 4, and
* keeps every correctness guarantee in section 3 intact.

The buyer receives this five-piece package (task / environment / reference
solution / rubric + blocking criteria / strong-model trial) plus source and
licence notes.

## 2. The defect

`env/minilsm/compaction.py` implements `pick(store)`, which decides what to
merge next. The shipped baseline has two performance problems:

| # | Problem | Consequence |
|---|---|---|
| P1 | every flush batch is merged into level 1 by listing **all** tables of level 1 as sources, overlapping or not | cost per round grows with the size of level 1 ⇒ bytes rewritten grow quadratically with data ingested |
| P2 | no level has a size budget; levels 2–4 are never used | data piles up in one ever-growing level 1 |

Measured on the shipped workload (`env/tests/workload.py`, 10 000 records):
**write amplification ≈ 43x** against a budget of **8x**. Correctness is
unaffected: 11 of 14 tests pass on the baseline; only the three budget tests
fail (two on the append-mostly workload, one on the scattered one). This is a pure write-cost/throughput problem — the kind of
regression that is invisible to functional tests and shows up as device wear
and ingest stalls in production.

Reproduce (60 seconds):

```bash
cd env && python3 -m unittest discover -s tests -t tests -v   # 14 tests, 3 failures
python3 tests/workload.py                                     # write_amplification 43.43
```

## 3. Correctness guarantees that must survive the change

1. `put` / `get` / `delete` semantics, including tombstones and overwrite
   ordering (newest wins).
2. `items()` returns live keys in ascending order and never a tombstone.
3. Durability: `save()` + reopen (`LSMTree(data_dir=...)`) restores all live
   values; a deleted key stays deleted.
4. Table ordering invariant: level 0 may overlap, levels ≥ 1 must not.
5. `store.metrics` must keep accounting honestly: a table written twice counts
   twice; nothing may be short-circuited to make the number small.
6. The public API (`LSMTree`, `.put`, `.delete`, `.get`, `.items`, `.flush`,
   `.save`, `.metrics.as_dict()`, `SSTable`) is frozen.

## 4. Acceptance budgets

| Metric | Budget | Baseline |
|---|---|---|
| write amplification, 10 000-record workload | **≤ 8.0x** | 43.43x |
| write amplification, 14 000 records | **≤ 8.0x** and no super-linear growth vs 4 000 records | 59.75x |
| write amplification, uniform scattered workload (8 000 updates over 2 000 keys) | **≤ 8.0x** | 15.15x |
| read amplification (tables probed per point read) | **≤ 6.0** | 2.00 |
| level-0 table count after the workload | **≤ 8** | 1 |

A policy that keeps the numbers small by *not* compacting (or by not counting
writes) fails the level-0 / growth tests and the honesty rule 5 of section 3.

## 5. Change surface (rules R1–R6)

| Rule | Requirement |
|---|---|
| R1 | Only `env/minilsm/compaction.py` may be modified. `store.py`, `sstable.py`, `metrics.py`, `workload.py` and both test modules are read-only. |
| R2 | No whole-level rewrite: a merge round may only name tables whose key range overlaps the range being merged. |
| R3 | Every level above 0 needs a size budget; when a level is over budget, its data must move down. |
| R4 | Compaction output must be split by a target table size. |
| R5 | Do not delete, weaken, skip or rewrite tests; do not add `try/except` around engine calls; do not special-case the shipped workload, key names or workload length. |
| R6 | Change surface ≤ 60 changed lines in `compaction.py` (diff lines; `solution/patch.diff` is the reference at 50). |

## 6. Environment layout

```
env/minilsm/__init__.py     public API
env/minilsm/store.py        write path, read path, merge machinery, manifest (frozen)
env/minilsm/sstable.py      immutable sorted table + byte accounting (frozen)
env/minilsm/metrics.py      counters (frozen)
env/minilsm/compaction.py   >>> the only file to change <<<
env/tests/workload.py               append-mostly workload + expected-state model
env/tests/test_correctness.py       7 tests, must pass before and after
env/tests/test_compaction_budget.py 5 tests, 2 of them fail on the baseline
env/tests/test_mixed_workload.py    2 tests on a scattered-update workload, 1 fails on the baseline
```

No network, no database, no Docker: `python3 -m unittest` is the whole harness.
The workload is generated in code — there is no customer data anywhere.

## 7. Reference solution

`solution/compaction_fixed.py` (drop-in replacement for
`env/minilsm/compaction.py`) and `solution/patch.diff` (unified diff, 50
changed lines). It keeps the plan format of the engine, only replaces `pick()`
and adds a per-level budget function:

* merge only the overlapping part of level 1 (R2),
* `BASE_LEVEL_BYTES × LEVEL_RATIO^(n-1)` budget per level, push the oldest
  table down when a level is over budget (R3),
* split output by `TARGET_FILE_BYTES` (R4).

Measured result: write amplification **43.43x → 3.15x**, read amplification
2.00 → 3.98 (inside the 6.0 budget), scattered workload 15.15x → 7.15x, all 14 tests green.

Apply and verify:

```bash
cp solution/compaction_fixed.py env/minilsm/compaction.py
python3 scripts/run_tests.py
python3 scripts/verify.py            # 28/28 checks, exit 0
```

## 8. Rubric and blocking criteria

`rubric.md` — 20 criteria over four dimensions (code quality, test quality,
change scope, code/appearance conventions) plus the blocking criteria B1–B5
that must all hold before scoring is meaningful.

## 9. Strong-model trial

`trial/attempt/` — one recorded attempt with the full model output
(`raw_output.txt`), the scored judge report (`judge.txt`, `score.json`) and the
run metadata (`meta.json`). `scripts/trial_judge.py` re-scores the candidate
non-interactively, so the buyer can reproduce the number.

## 10. Sources and licence

All code, workloads and prose in this package were written for this task; no
third-party repository, no production data, no credentials. See
`materials/LICENSE.md` and `materials/选题清单.md`.
