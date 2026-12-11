#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"
iverilog -g2012 -I rtl -o "$OUT/break.vvp" rtl/break_watch.v tb/tb_uart_break.v
vvp "$OUT/break.vvp" | tee "$OUT/break.log"
grep -q "TB_PASS" "$OUT/break.log"
echo "BREAK_PASS" | tee -a "$OUT/break.log"

# 四点落点矩阵（前段/中段/后段/紧贴帧尾 + 干净对照），按当前持久化口径对拍。
"$ROOT/scripts/run_break_matrix.sh" > "$OUT/break_matrix_run.log" 2>&1
cat "$OUT/break_matrix_run.log" >> "$OUT/break.log"
grep -q "MATRIX_PASS" "$OUT/break_matrix_run.log"
echo "BREAK_MATRIX_PASS" | tee -a "$OUT/break.log"
