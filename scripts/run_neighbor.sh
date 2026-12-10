#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"
iverilog -g2012 -I rtl -o "$OUT/neighbor.vvp" rtl/dual_lane.v tb/tb_neighbor_dual.v
vvp "$OUT/neighbor.vvp" | tee "$OUT/neighbor.log"
grep -q "TB_PASS" "$OUT/neighbor.log"
echo "NEIGHBOR_PASS" | tee -a "$OUT/neighbor.log"
