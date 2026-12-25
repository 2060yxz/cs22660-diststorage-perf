# 验收标准对照与复跑（AC1–AC4）

本文件把买方的四条验收标准逐条落到**具体文件 + 可复跑命令 + 期望输出**。
所有命令只需 Python ≥3.10 标准库，不联网、不需要数据库、不需要容器。

公开仓库：<https://github.com/2060yxz/cs22660-diststorage-perf>
交付 commit：见 `git rev-parse HEAD`（branch `main`，public，匿名可 clone）——本文件本身随最新一次文档修订提交，故以 clone 后的实际 HEAD 为准
文件数：`git ls-tree -r --name-only HEAD | wc -l` = 36（含本文件与 `docs/verify/` 下 3 张原始输出截图 + 1 份 verify 全量日志）。

```bash
git clone https://github.com/2060yxz/cs22660-diststorage-perf
cd cs22660-diststorage-perf
git rev-parse HEAD     # 回显 clone 到的 main 顶端 commit
```

---

## AC1 —— 一道完整的「分布式存储 · Performance Optimization」题：任务、环境、参考解、Rubric、Blocking Criteria 齐全

| 件 | 文件 | 复跑命令 | 期望输出 |
|---|---|---|---|
| 任务 | `task.md`（10 章：任务 / 缺陷 / 正确性保证 / 预算 / 变更面 / 环境布局 / 参考解 / Rubric / 试做 / 来源授权） | `head -60 task.md` | 章节标题与 R1–R6 规则 |
| 环境 | `env/minilsm/`（`store.py` 写读路径与合并、`sstable.py` 字节计量、`metrics.py` 计数、`compaction.py` 待修的缺陷策略） | `ls env/minilsm` | 4 个源文件 |
| 环境（测试） | `env/tests/`（`workload.py` 确定性合成负载、`test_correctness.py`、`test_compaction_budget.py`、`test_mixed_workload.py`） | `python3 scripts/run_tests.py`（出厂态）/ `python3 scripts/run_tests.py --fixed`（参考解）| 出厂态 `Ran 14 tests` / `FAILED (failures=3)`、`write_amplification 43.4348`；参考解 `Ran 14 tests` / `OK`、`write_amplification 3.153` |
| 单看负载指标 | `python3 env/tests/workload.py` | 只跑出厂树负载，输出 `write_amplification 43.4348`（**这是缺陷态的数字**，不是修好后的值）；修好后的 3.153 要用上面的 `scripts/run_tests.py --fixed` |
| 参考解 | `solution/compaction_fixed.py`、`solution/patch.diff`（50 行 diff，只碰一个文件） | `python3 scripts/run_tests.py --fixed` | `Ran 14 tests` / `OK`，`write_amplification 3.153` |
| Rubric | `rubric.md`，判据 C1–C20，四维 100 分 | `head -80 rubric.md` | C1–C20 与四维分值 |
| Blocking Criteria | `rubric.md` 的 B1–B5（缺陷可复现 / 改后全绿 / 双负载达标 / 不得作弊 / 变更面） | `grep -n "B1\|B2\|B3\|B4\|B5" rubric.md` | 五条硬闸 |
| 总核验 | `scripts/verify.py`（机器可执行的 28 项检查） | `python3 scripts/verify.py`（等价 `bash scripts/verify.sh`） | `28/28 checks passed`，退出码 0 |
| 复跑日志原文 | `docs/verify/01-基线复跑.log`、`docs/verify/02-参考解复跑.log` | `cat docs/verify/*.log` | 原始命令输出 |
| 需求落点表 | `docs/需求落点对照表.md` | `cat docs/需求落点对照表.md` | AC ↔ 文件 ↔ 命令对照 |

缺陷可复现：出厂树 3 条预算用例失败（append-mostly 2 条 + scattered 1 条），
功能用例 11/14 全绿 —— 这是纯代价模型缺陷，功能测试看不出，正是专家档的考点。

---

## AC2 —— Rubric 准确可执行，覆盖代码质量 / 测试质量 / 修改范围 / 代码规范

| 维度 | 判据 | 内容 | 可执行性 |
|---|---|---|---|
| 代码质量 30 分 | C1–C6 | 只走文档化的计划格式（`sources` / `output_level` / `target_file_bytes`）、重叠过滤用 `overlaps()`、预算写成具名常量、输出按目标大小切分、终止性有论证、新旧顺序保持 newest-first | `scripts/verify.py` 的 S 组检查 |
| 测试质量 25 分 | C7–C11 | 预算用例显式命名 8.0x 预算并打印实测值；负载确定性（seed 22660）无随机漂移；期望态由 `workload.expected_state` 独立建模，不拿引擎自证；含规模测试（4k→14k 不得超线性） | `scripts/run_tests.py` + 判分脚本 |
| 修改范围 20 分 | C12–C15 | 单文件、≤60 行（参考解 50 行）、公开 API 冻结、零新依赖 | verify.py 的 S4 校验 patch 只碰一个文件且 ≤60 行 |
| 代码规范 25 分 | C16–C20 | 模块文档串逐条列 R2/R3/R4、函数文档串写契约、命名与引擎一致、4 空格且 ≤100 列、交付正文逐条对照文件与命令 | AST + 文本扫描 |

机制核验（不是人工打分）：
- `verify.py` 的 **B1** 在出厂树上复现缺陷（写放大 43.43x）；
- **B7** 量化「修完真的降了代价」：43.43x → 3.15x；
- **B8** 验证代价不随数据量超线性增长：2.95x@4k → 3.41x@14k；
- **B11** 在**未见过**的统一负载上再验一次预算（5.94x ≤ 8.0x）且取值无错（mismatches=0）——
  防止解法只对固定负载特判；
- **B12** 扫 `try/except` 包住引擎调用；
- **B13** 校验测试文件未被改动（无 skip / 无 xfail / 无预算数字被改）；
- **B14** 扫凭证形状（结果 clean）；
- **B15** 扫已入库字节码产物（0 个 .pyc）。

---

## AC3 —— 附至少一个主流强模型试做结果

| 件 | 文件 |
|---|---|
| 试做题面（只给缺陷描述、预算、R1–R6；**不给**参考解与 rubric） | `trial/attempt/prompt.md` |
| 模型原始输出（逐字保留，未清洗未截断） | `trial/attempt/raw_output.txt` |
| 模型给出的候选实现 | `trial/attempt/candidate_compaction.py` |
| 逐条判分 | `trial/attempt/score.json` |
| 人读版判分明细 | `trial/attempt/judge.txt` |
| 模型 / 通道 / 输入范围 / 披露 | `trial/attempt/meta.json` |

复跑：

```bash
python3 scripts/trial_judge.py --candidate trial/attempt/candidate_compaction.py
# => criteria 16/19 applicable, blocking_met=True, score 84/100
```

结果与失分（不利记录一并保留）：

| 项 | 值 |
|---|---|
| 用例 | 14/14 通过 |
| 写放大 | 43.43x → 3.50x |
| 散布负载写放大 | 6.61x（预算 8.0x） |
| 改动行数 | 40 |
| 判分 | 16/19 可用项 = **84/100** |
| Blocking | B1–B5 **全部达成** |
| 失分 | C5（未论证终止性）、C16（模块文档串未列规则）、C17（无函数文档串） |

另附一条更早的失败记录：试做前先试过更省事的改法（只做重叠合并、不做层级预算），
只过 13/14，散布负载 12.5x 超预算失败 —— 这正是 `env/tests/test_mixed_workload.py` 存在的理由，
`judge.txt` 里原文保留。

**披露（重要，请一并计入你的判断）**：试做模型 `deepseek-v4.1-flash-1017` 与出题模型为同一实例，
且题面已给出缺陷位置与方向 ⇒ **84/100 是「已知解法前提下的上界」，不是独立盲测**。
`judge.txt` 与 `meta.json` 均原文写明。若需要独立数字：换一条未参与出题的模型通道，
跑同一条 `scripts/trial_judge.py --candidate <file>` 即可，判分脚本不需要改。

---

## AC4 —— 附来源与授权说明

| 项 | 内容 |
|---|---|
| 逐项来源 | `materials/LICENSE.md`：引擎 / 测试 / 负载 / 参考解 / 脚本 / 文档 逐项声明原创，第三方清单 `None`，仅用 Python 标准库 |
| 授权范围 | 允许用于 AI 模型训练、微调、评测与基准测试；允许改写、删减、翻译；整体再分发需保留 `LICENSE` 与 `materials/LICENSE.md` |
| 数据合规 | 无生产数据、无个人信息、无凭证、无网络调用；`verify.py` 的 B14 扫描凭证形状结果 clean |
| 选题去重 | `materials/选题清单.md`：与同系列 22547（编译器/解释器 · 逃逸分析 · 正确性缺陷）区分，本单为 Performance Optimization × 分布式存储 × 压缩写放大 |

---

## 一句话复现全部结论

```bash
git clone https://github.com/2060yxz/cs22660-diststorage-perf && cd cs22660-diststorage-perf
python3 scripts/run_tests.py            # 出厂：14 tests, 3 failures, write_amplification 43.4348
python3 scripts/run_tests.py --fixed    # 参考解：14 tests OK, write_amplification 3.153
python3 scripts/verify.py               # 28/28 checks passed（等价 bash scripts/verify.sh）
python3 scripts/trial_judge.py --candidate trial/attempt/candidate_compaction.py   # 84/100, blocking met
```

环境：Python ≥3.10（实测 3.13.5），零第三方依赖，不需要网络与数据库；
总核验约 6 秒（出厂套件 0.8 秒，参考解 0.7 秒）。
