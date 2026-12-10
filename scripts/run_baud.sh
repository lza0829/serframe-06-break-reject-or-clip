#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"
iverilog -g2012 -I rtl -o "$OUT/baud.vvp" rtl/baud_gen.v tb/tb_uart_baud.v
vvp "$OUT/baud.vvp" | tee "$OUT/baud.log"
grep -q "TB_PASS" "$OUT/baud.log"
echo "BAUD_PASS" | tee -a "$OUT/baud.log"
