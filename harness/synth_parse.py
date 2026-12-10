from __future__ import annotations
from pathlib import Path

RUNS = Path(__file__).resolve().parents[1] / "data" / "runs"


def latch_hit(log: str) -> bool:
    """Avoid matching yosys internal pass name proc_dlatch."""
    low = (log or "").lower()
    if "inferred latch" in low or "latches were inferred" in low:
        return True
    for token in ("$_dlatch", "$dlatch", "\\$_dlatch", "\\$dlatch"):
        if token in low:
            return True
    return False


def synth_status() -> dict:
    p = RUNS / "synth.log"
    if not p.exists():
        return {"latch_hit": True, "lines": ["尚未跑综合晾单"]}
    text = p.read_text(encoding="utf-8", errors="replace")
    return {
        "latch_hit": latch_hit(text) or ("SYNTH_PASS" not in text),
        "lines": [ln for ln in text.splitlines() if ln.strip()][-8:] or ["（空）"],
    }
