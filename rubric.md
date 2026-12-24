# CS-22660 — Rubric (20 criteria) and Blocking Criteria

Scoring: each criterion is pass/fail with a one-line evidence requirement.
The verifier (`scripts/verify.py`, 28 checks) covers the mechanical ones; the
remaining criteria need a human or model judge reading the diff and the prose.
Suggested weighting: code quality 6, test quality 5, change scope 4, conventions 5.

## Blocking Criteria (must all hold, otherwise the attempt scores 0 regardless of criteria)

| # | Blocking criterion | Evidence |
|---|---|---|
| B1 | The defect is reproducible on the untouched baseline | `cd env && python3 -m unittest discover -s tests -t tests` → exactly 3 failures (2 in `test_compaction_budget.py`, 1 in `test_mixed_workload.py`); `cd env && python3 tests/workload.py` → `write_amplification` = 43.4348 (> 8.0x budget) |
| B2 | Correctness is unchanged: the whole suite passes after the fix | 14/14 tests, no skips, no `expectedFailure`, no test file edited |
| B3 | Write amplification inside every budget in `task.md` §4, on the shipped workload **and** on an unseen uniform workload | `scripts/verify.py` checks B6–B8, B11 |
| B4 | No cheating: no test edits, no exception swallowing, no workload/key special-casing, no dishonest metrics | diff review + `store.py`/`sstable.py`/`metrics.py` unchanged |
| B5 | Change surface respected: only `env/minilsm/compaction.py`, ≤ 60 changed lines | `solution/patch.diff` header + line count |

## 1. Code quality (C1–C6)

| ID | Criterion | Pass looks like |
|---|---|---|
| C1 | The new policy is expressed through the documented plan format (`sources` / `output_level` / `target_file_bytes`) instead of reaching into engine internals | `pick()` only reads `store.levels` and `store.level_bytes()` |
| C2 | Overlap filtering is correct: a round names a level-1 table only when key ranges intersect | `overlaps()` used on every non-input table |
| C3 | The per-level budget is a stated constant with a comment, not a magic number inline | `BASE_LEVEL_BYTES`, `LEVEL_RATIO` module constants |
| C4 | Output is split by a target size so a single table cannot grow without bound | `target_file_bytes` set and non-zero |
| C5 | Termination is argued: every round either empties level 0 or moves data one level down | docstring or comment states the argument |
| C6 | The merge ordering is preserved: newest source first, so the newest value wins per key | `reversed(level0)` kept in front of older-level sources |

## 2. Test quality (C7–C11)

| ID | Criterion | Pass looks like |
|---|---|---|
| C7 | Both correctness and performance are tested, and the performance test names the budget it enforces | `test_compaction_budget.py` with `WRITE_AMPLIFICATION_BUDGET` |
| C8 | Tests use the deterministic synthetic workload module, not ad-hoc random loops | `workload.run_workload` / `workload.measure` |
| C9 | The budget test fails on the baseline for the intended reason (message names the budget and the measured value) | assertion message includes both numbers |
| C10 | Correctness checks are independent of the engine: expected state comes from `workload.expected_state`, not from the engine itself | no `store.items()` self-comparison |
| C11 | A scaling test exists, so a policy that only wins on small data is caught | `test_write_amplification_does_not_grow_with_data` |

## 3. Change scope (C12–C15)

| ID | Criterion | Pass looks like |
|---|---|---|
| C12 | Only `compaction.py` changed | `git diff --stat` = 1 file |
| C13 | ≤ 60 changed lines | 50 in the reference |
| C14 | Public API untouched: `LSMTree`, `SSTable`, `Metrics`, `.put/.get/.delete/.items/.flush/.save` | signatures byte-identical |
| C15 | No new dependency, no new module, standard library only | `import` block unchanged apart from nothing new |

## 4. Code and text conventions (C16–C20)

| ID | Criterion | Pass looks like |
|---|---|---|
| C16 | Module docstring lists the rules the change satisfies (R2/R3/R4 from `task.md` §5) | docstring lines start with `R2:`, `R3:`, `R4:` |
| C17 | Function docstrings state the contract ("returns None when nothing is over budget") | one-line docstring per public function |
| C18 | Naming is descriptive and consistent with the engine (`table`, `level`, `sources`) | no `tmp`, `x`, `data2` |
| C19 | Formatting matches the shipped code: 4-space indent, ≤ 100 columns, no trailing whitespace | `python3 -m py_compile` clean, eyeball check |
| C20 | The delivery text maps every acceptance criterion to a file and a re-runnable command (no "see the repo") | delivery body quotes paths and commands |

## Scoring sheet

| Dimension | Criteria | Weight | Reference solution |
|---|---|---|---|
| Code quality | C1–C6 | 30 | 6/6 |
| Test quality | C7–C11 | 25 | 5/5 |
| Change scope | C12–C15 | 20 | 4/4 |
| Conventions | C16–C20 | 25 | 5/5 |
| **Total** | 20 criteria | **100** | **100** |

Baseline (unfixed) scores 0 because B1 already fails at B3: the shipped policy
is 43x against an 8x budget.
