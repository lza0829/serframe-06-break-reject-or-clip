from __future__ import annotations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"
FIX = ROOT / "data" / "fixtures"


def sim_banner() -> str:
    p = RUNS / "sim.log"
    if not p.exists():
        return "尚未跑发沿线拍"
    text = p.read_text(encoding="utf-8", errors="replace")
    if "TB_PASS" in text:
        return "回路对读已绿"
    return "回路对读未绿"


def scenario_rows() -> list[list[str]]:
    names = (FIX / "scenario_names.txt").read_text(encoding="utf-8").splitlines()
    ok = (RUNS / "sim.log").exists() and "TB_PASS" in (RUNS / "sim.log").read_text(
        encoding="utf-8", errors="replace"
    )
    rows = []
    for i, n in enumerate(names[:8], 1):
        rows.append([str(i), n, "过" if ok else "待跑"])
    return rows
