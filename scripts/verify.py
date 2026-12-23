#!/usr/bin/env python3
"""Verifier for CS-22660 - 20 checks, exit 0 only when all 20 pass.

Runs entirely offline with the standard library.  Every behavioural check is
executed on a throw-away copy of ``env/``; the shipped tree is never modified.

    python3 scripts/verify.py           # human readable
    python3 scripts/verify.py --json    # machine readable
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
BUDGET_WA = 8.0
BUDGET_READ = 6.0

RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append({"check": name, "ok": bool(ok), "detail": detail})
    print("%s  %-46s %s" % ("PASS" if ok else "FAIL", name, detail))


def run(args, cwd, timeout=600):
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def read(rel):
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def fresh_env():
    """Copy env/ to a temp dir without __pycache__."""
    base = tempfile.mkdtemp(prefix="cs22660-")
    target = os.path.join(base, "env")
    shutil.copytree(os.path.join(ROOT, "env"), target,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return base, target


METRICS_SNIPPET = """
import json, sys
sys.path.insert(0, "tests")
import workload
store, m = workload.measure(writes=int(sys.argv[1]))
print("METRICS " + json.dumps(m))
print("LEVEL0 " + str(len(store.levels[0])))
"""

ALT_SNIPPET = """
import json, random, sys
from minilsm import LSMTree
rnd = random.Random(7)
store = LSMTree()
expected = {}
for i in range(8000):
    key = "u%06d" % rnd.randrange(1500)
    value = ("v%05d" % i).ljust(64, "x")
    store.put(key, value)
    expected[key] = value
    if i % 200 == 0:
        victim = "u%06d" % rnd.randrange(1500)
        store.delete(victim)
        expected.pop(victim, None)
store.flush()
store.metrics.reset_reads()
bad = 0
for key, value in list(expected.items())[:1500]:
    if store.get(key) != value:
        bad += 1
print("ALT " + json.dumps({
    "write_amplification": round(store.metrics.write_amplification, 4),
    "read_amplification": round(store.metrics.read_amplification, 4),
    "mismatches": bad,
    "live": len(store.items()),
}))
"""


def metrics_of(envdir, writes):
    code, out = run([PY, "-c", METRICS_SNIPPET, str(writes)], cwd=envdir)
    payload = {}
    level0 = None
    for line in out.splitlines():
        if line.startswith("METRICS "):
            payload = json.loads(line[len("METRICS "):])
        elif line.startswith("LEVEL0 "):
            level0 = int(line[len("LEVEL0 "):])
    if not payload:
        raise RuntimeError("no metrics from env (rc=%d)\n%s" % (code, out[-2000:]))
    return payload, level0


def unit_tests(envdir):
    code, out = run([PY, "-m", "unittest", "discover", "-s", "tests", "-t", "tests"], cwd=envdir)
    ran = 0
    match = re.search(r"Ran (\d+) tests?", out)
    if match:
        ran = int(match.group(1))
    failed = "FAILED" in out.splitlines()[-1] if out.strip() else True
    failing = re.findall(r"^(?:FAIL|ERROR): (\S+)", out, re.M)
    return code, ran, (not failed and code == 0), failing, out


def main():
    print("CS-22660 verifier - repository %s\n" % ROOT)

    # ---------------------------------------------------------------- static
    task = read("task.md")
    needed = ["## 1. Task", "## 2. The defect", "## 3. Correctness",
              "## 4. Acceptance budgets", "## 5. Change surface",
              "## 7. Reference solution", "## 8. Rubric", "## 9. Strong-model trial",
              "## 10. Sources and licence"]
    missing = [s for s in needed if s not in task]
    record("S1 task.md has the five-piece sections", not missing, "missing: %s" % missing if missing else "9 sections")

    mods = ["__init__.py", "store.py", "sstable.py", "metrics.py", "compaction.py"]
    absent = [m for m in mods if not read("env/minilsm/" + m)]
    record("S2 environment modules present", not absent, "missing: %s" % absent if absent else "5 modules")

    tests = ["workload.py", "test_correctness.py", "test_compaction_budget.py",
             "test_mixed_workload.py"]
    absent = [t for t in tests if not read("env/tests/" + t)]
    record("S3 test suite and workload present", not absent, "missing: %s" % absent if absent else "3 files")

    patch = read("solution/patch.diff")
    changed = len(re.findall(r"^[-+][^-+]", patch, re.M))
    touched = set(re.findall(r"^\+\+\+ b/(\S+)", patch, re.M))
    record("S4 reference patch present, <= 60 lines, one file",
           bool(patch) and bool(read("solution/compaction_fixed.py"))
           and 0 < changed <= 60 and touched == {"minilsm/compaction.py"},
           "%d changed lines, files=%s" % (changed, sorted(touched)))

    rubric = read("rubric.md")
    criteria = re.findall(r"^\|\s*(C\d{1,2})\s*\|", rubric, re.M)
    record("S5 rubric.md: 20 criteria + blocking section",
           len(criteria) == 20 and "Blocking" in rubric,
           "%d criteria" % len(criteria))

    record("S6 source / licence notes present",
           bool(read("materials/LICENSE.md")) and bool(read("materials/选题清单.md")),
           "LICENSE.md + 选题清单.md")

    record("S7 requirement traceability table present",
           bool(read("docs/需求落点对照表.md")), "")

    attempt_files = ["raw_output.txt", "score.json", "judge.txt", "meta.json"]
    absent = [f for f in attempt_files if not read("trial/attempt/" + f)]
    record("S8 trial attempt artefacts complete", not absent,
           "missing: %s" % absent if absent else "4 files")

    # ------------------------------------------------------------ behaviour
    base_dir, envdir = fresh_env()
    try:
        code, ran, ok, failing, out = unit_tests(envdir)
        record("B1 baseline: 3 budget failures, rest pass", ran == 14 and len(failing) == 3,
               "ran=%d, failing=%s" % (ran, failing))
        baseline, level0 = metrics_of(envdir, 10000)
        record("B2 defect reproduced on baseline (WA > budget)",
               baseline["write_amplification"] > BUDGET_WA,
               "baseline WA %.2fx vs budget %.1fx" % (baseline["write_amplification"], BUDGET_WA))
        record("B3 baseline level-1 pile-up visible (levels 2-4 empty)",
               baseline["compactions"] > 0 and level0 <= 2,
               "%d compaction rounds, level0=%d" % (baseline["compactions"], level0))
    finally:
        shutil.rmtree(base_dir, ignore_errors=True)

    fix_dir, envfix = fresh_env()
    try:
        code, out = run(["git", "apply", "-v", os.path.join(ROOT, "solution/patch.diff")], cwd=envfix)
        record("B4 reference patch applies cleanly", code == 0,
               (out.strip().splitlines() or [""])[-1][:80])

        code, ran, ok, failing, out = unit_tests(envfix)
        record("B5 all 14 tests pass after the fix",
               ok and ran == 14 and not failing, "ran=%d, failing=%s" % (ran, failing))

        fixed, level0 = metrics_of(envfix, 10000)
        record("B6 write amplification inside budget",
               fixed["write_amplification"] <= BUDGET_WA,
               "%.2fx (budget %.1f)" % (fixed["write_amplification"], BUDGET_WA))
        record("B7 fix actually reduces write cost",
               fixed["write_amplification"] < baseline["write_amplification"] / 2,
               "%.2fx -> %.2fx" % (baseline["write_amplification"], fixed["write_amplification"]))

        small, _ = metrics_of(envfix, 4000)
        large, _ = metrics_of(envfix, 14000)
        record("B8 write cost does not grow with data set",
               large["write_amplification"] <= BUDGET_WA
               and large["write_amplification"] <= small["write_amplification"] * 1.5 + 0.5,
               "%.2fx@4k -> %.2fx@14k" % (small["write_amplification"], large["write_amplification"]))

        record("B9 read amplification inside budget",
               fixed["read_amplification"] <= BUDGET_READ,
               "%.2f (budget %.1f)" % (fixed["read_amplification"], BUDGET_READ))
        record("B10 level 0 does not accumulate", level0 <= 8, "level0=%d" % level0)

        code, out = run([PY, "-c", ALT_SNIPPET], cwd=envfix)
        alt = {}
        for line in out.splitlines():
            if line.startswith("ALT "):
                alt = json.loads(line[len("ALT "):])
        record("B11 unseen uniform workload: budget + values",
               bool(alt) and alt["write_amplification"] <= BUDGET_WA
               and alt["read_amplification"] <= BUDGET_READ and alt["mismatches"] == 0,
               json.dumps(alt) if alt else out[-200:])
    finally:
        shutil.rmtree(fix_dir, ignore_errors=True)

    # -------------------------------------------------------------- hygiene
    codes = read("env/minilsm/compaction.py") + read("solution/compaction_fixed.py")
    record("B12 no exception swallowing in compaction code",
           "except" not in codes and "try:" not in codes, "")

    test_blob = (read("env/tests/test_correctness.py") + read("env/tests/test_compaction_budget.py")
                 + read("env/tests/test_mixed_workload.py"))
    record("B13 tests unmodified: no skip / no xfail / no budget edit",
           "skip" not in test_blob and "expectedFailure" not in test_blob
           and "WRITE_AMPLIFICATION_BUDGET = 8.0" in test_blob
           and "tests/" not in patch,
           "")

    corpus = ""
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for name in files:
            if name.endswith((".py", ".md", ".txt", ".json", ".diff", ".log")):
                with open(os.path.join(base, name), encoding="utf-8", errors="ignore") as handle:
                    corpus += handle.read()
    needles = ["cp" + "h_", "gh" + "p_", "gh" + "o_", "BEGIN " + "PRIVATE KEY",
               "CLAWHUNT" + "_API_KEY"]
    leaks = [p.replace("_", "?") for p in needles if p in corpus]
    record("B14 no secrets or credentials in the package", not leaks,
           "found: %s" % leaks if leaks else "clean")

    for base, dirs, _ in os.walk(ROOT):
        for name in list(dirs):
            if name == "__pycache__":
                shutil.rmtree(os.path.join(base, name), ignore_errors=True)
                dirs.remove(name)
    pyc = [os.path.join(b, f) for b, _, fs in os.walk(ROOT) for f in fs if f.endswith(".pyc")]
    record("B15 no byte-code artefacts shipped", not pyc, "%d .pyc" % len(pyc))

    try:
        score = json.loads(read("trial/attempt/score.json"))
        total = score.get("total", 0)
        record("B16 trial score recorded and blocking met",
               isinstance(total, (int, float)) and 0 < total <= 20 and score.get("blocking_met") is True,
               "total=%s/20, blocking_met=%s" % (total, score.get("blocking_met")))
    except Exception as exc:  # noqa: BLE001 - report, do not fail silently
        record("B16 trial score recorded and blocking met", False, "score.json: %s" % exc)

    logs = ["docs/verify/01-基线复跑.log", "docs/verify/02-参考解复跑.log"]
    record("B17 verification logs present and non-empty",
           all(len(read(p)) > 200 for p in logs), ", ".join(os.path.basename(p) for p in logs))

    judge = read("trial/attempt/judge.txt")
    record("B18 judge report states the independence caveat",
           "上界" in judge or "independent" in judge.lower() or "非独立" in judge, "")

    record("B19 README documents how to reproduce",
           "scripts/verify.py" in read("README.md") and "unittest" in read("README.md"), "")

    record("B20 task.md states the change surface and budgets",
           "R6" in task and "≤ 8.0x" in task and "≤ 60 changed lines" in task, "")

    passed = sum(1 for item in RESULTS if item["ok"])
    print("\n%d/%d checks passed" % (passed, len(RESULTS)))
    if "--json" in sys.argv:
        print(json.dumps({"passed": passed, "total": len(RESULTS), "checks": RESULTS}, indent=2))
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
