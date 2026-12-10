from __future__ import annotations
from pathlib import Path

FIX = Path(__file__).resolve().parents[1] / "data" / "fixtures"


def byte_rows() -> list[list[str]]:
    rows = []
    for ln in (FIX / "byte_expect.txt").read_text(encoding="utf-8").splitlines():
        parts = ln.split()
        if len(parts) >= 2:
            rows.append([parts[0], parts[1]])
    return rows


def parity_rows() -> list[list[str]]:
    rows = []
    for ln in (FIX / "parity_cases.txt").read_text(encoding="utf-8").splitlines():
        rows.append(ln.split())
    return rows
