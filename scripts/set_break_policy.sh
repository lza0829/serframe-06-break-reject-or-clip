#!/bin/sh
# 切换断流后处理口径并持久化：scripts/set_break_policy.sh allred|cutbad
# 切换后重跑 scripts/run_break_matrix.sh 即可看到四点样本后续成品整份对调。
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
MODE="${1:-}"
if [ -z "$MODE" ]; then
    echo "usage: $0 allred|cutbad" >&2
    exit 2
fi
exec python3 -m harness.policy_store set "$MODE" source=cli
