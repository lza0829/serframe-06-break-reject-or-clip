#!/bin/sh
# 断流四点落点矩阵：编译 tb_break_matrix 并按口径跑 前段/中段/后段/紧贴帧尾 + 干净对照。
# 用法: scripts/run_break_matrix.sh [allred|cutbad]
# 不传口径时读取 policies/active_break_policy.txt（冷启动持久选择）。
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
. "$ROOT/scripts/eda_env.sh"
cd "$ROOT"

if [ "$#" -ge 1 ] && [ -n "$1" ]; then
    exec python3 -m harness.break_matrix run --policy "$1"
fi
exec python3 -m harness.break_matrix run
