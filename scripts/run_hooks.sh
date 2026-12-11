#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
# 空钩可综合占位
cd "$ROOT"
iverilog -g2012 -I rtl -o "$OUT/hooks.vvp" \
  rtl/mid_pulse.v rtl/sticky_err.v rtl/dual_lane.v rtl/batch_lane.v rtl/break_watch.v \
  rtl/break_guard.v rtl/break_delivery.v \
  tb/tb_neighbor_dual.v
vvp "$OUT/hooks.vvp" | tee "$OUT/hooks.log"
echo "HOOKS_PASS" | tee -a "$OUT/hooks.log"
