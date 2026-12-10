#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
"$ROOT/scripts/run_sim.sh"
"$ROOT/scripts/run_parity.sh"
"$ROOT/scripts/run_baud.sh"
echo "BATCH_PASS" | tee "$ROOT/data/runs/batch.log"
