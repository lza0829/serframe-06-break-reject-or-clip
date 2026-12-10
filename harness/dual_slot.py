from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FIX = Path(__file__).resolve().parents[1] / "data" / "fixtures"


def _read_slot(name: str) -> list[str]:
    p = FIX / name / "bytes.txt"
    return [ln.strip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def probe_parallel() -> dict:
    with ThreadPoolExecutor(max_workers=2) as pool:
        fa = pool.submit(_read_slot, "slot_a_line")
        fb = pool.submit(_read_slot, "slot_b_line")
        a, b = fa.result(), fb.result()
    leaked = a == b
    return {
        "a": a,
        "b": b,
        "ok": (not leaked) and bool(a) and bool(b),
        "note": "两槽字节串相同，疑串改" if leaked else "两槽私有读数分开",
    }
