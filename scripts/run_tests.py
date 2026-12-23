#!/usr/bin/env python3
"""Run the shipped test suite of the env tree.

    bash scripts/run_tests.sh            # baseline (expect 2 failures)
    bash scripts/run_tests.sh --fixed    # apply reference solution in a temp copy
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    fixed = "--fixed" in sys.argv
    workdir = tempfile.mkdtemp(prefix="cs22660-run-")
    envdir = os.path.join(workdir, "env")
    shutil.copytree(os.path.join(ROOT, "env"), envdir,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    try:
        if fixed:
            code = subprocess.call(["git", "apply", os.path.join(ROOT, "solution/patch.diff")],
                                   cwd=envdir)
            if code:
                print("patch did not apply")
                return code
            print("== mode: reference solution applied ==")
        else:
            print("== mode: shipped baseline ==")
        code = subprocess.call([sys.executable, "-m", "unittest", "discover",
                                "-s", "tests", "-t", "tests", "-v"], cwd=envdir)
        print("\n== metrics ==")
        subprocess.call([sys.executable, "tests/workload.py"], cwd=envdir)
        return code
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
