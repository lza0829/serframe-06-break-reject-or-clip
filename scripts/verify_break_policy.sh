#!/bin/sh
# 断流后处理口径 · 交付总验收（双口径四点矩阵 + 整份对调 + 冷启动 + 两道门禁 + 邻线双读）。
# 任一硬要求不满足则退出非零。
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
. "$ROOT/scripts/eda_env.sh"
cd "$ROOT"
exec python3 -m harness.acceptance "$@"
