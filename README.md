# CS-22660 — minilsm write amplification (Performance Optimization, expert)

A self-contained task package: an LSM-tree engine whose compaction policy
rewrites whole levels, so write amplification is ~43x against an 8x budget.
The taker may only replace `env/minilsm/compaction.py`.

```
task.md                 task statement, defect, budgets, rules R1-R6, layout
rubric.md               20 criteria over 4 dimensions + blocking B1-B5
env/minilsm/            the engine (only compaction.py is editable)
env/tests/              14 tests: correctness, append-mostly budget, scattered budget
solution/               reference compaction policy + unified diff (50 lines)
scripts/verify.py       all checks, offline          -> 28/28
scripts/trial_judge.py  re-scores a candidate        -> 16/19 = 84/100
scripts/run_tests.sh    runs the suite (--fixed applies the reference)
trial/attempt/          recorded strong-model attempt (output + score + caveats)
materials/              licence, provenance, topic list
docs/                   AC traceability, raw run logs
```

## Reproduce everything

```bash
python3 scripts/run_tests.py          # shipped baseline: 14 tests, 3 failures
python3 scripts/run_tests.py --fixed  # reference solution: 14/14 pass
python3 scripts/verify.py          # 28/28 checks, exit 0
bash scripts/verify.sh               # same thing, shell entry (equivalent)
python3 scripts/trial_judge.py --candidate trial/attempt/candidate_compaction.py
```

Or run the suite by hand:

```bash
cd env && python3 -m unittest discover -s tests -t tests -v
python3 env/tests/workload.py          # writes metrics: write_amplification 43.43
```

## Measured (this machine, Python 3.13.5, no network)

| Metric | Baseline | Reference | Budget |
|---|---|---|---|
| write amplification, 10 000 records | 43.43x | 3.15x | ≤ 8.0x |
| write amplification, 14 000 records | 59.75x | 3.41x | ≤ 8.0x |
| write amplification, scattered updates (8 000 updates over 2 000 keys) | 15.15x | 7.15x | ≤ 8.0x |
| read amplification | 2.00 | 3.98 | ≤ 6.0 |
| tests passing | 11/14 | 14/14 | 14/14 |

Python standard library only; there is no data file, no network call and no
credential anywhere in the package.

Licence: MIT for code, CC BY 4.0 for prose — see `materials/LICENSE.md`.

## 验收标准对照与复跑

买方的四条验收标准（AC1–AC4）逐条对应到**文件 + 可复跑命令 + 期望输出**，见
[`AC对照与复跑.md`](AC对照与复跑.md)。最短复现路径：

```bash
python3 scripts/run_tests.py            # 出厂：14 tests, 3 failures, write_amplification 43.43x
python3 scripts/run_tests.py --fixed    # 参考解：14 tests OK, write_amplification 3.15x
python3 scripts/verify.py               # 28/28 checks passed
python3 scripts/trial_judge.py --candidate trial/attempt/candidate_compaction.py   # 84/100, blocking met
```

注意 `trial/attempt/meta.json` 里的披露：试做模型与出题模型为同一实例、题面已给出缺陷位置，
故 84/100 是「已知解法前提下的上界」，不是独立盲测。
