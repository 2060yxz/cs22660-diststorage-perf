#!/usr/bin/env bash
# 薄包装：等价于 python3 scripts/verify.py（Buyer 正文里引用的入口）
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$DIR/verify.py" "$@"
