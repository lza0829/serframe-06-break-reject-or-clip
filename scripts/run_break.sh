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
