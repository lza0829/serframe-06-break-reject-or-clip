"""串帧控制面：只回 title/summary/lines/table/tables/report，禁止把原始结构包甩给页面。

断流后处理口径是可切换的持久化控制面（harness.policy_store）：
- GET  /api/policy   读取当前生效口径与两种口径元数据
- POST /api/policy   切换并落盘（冷启动后仍是同一口径）
- POST /api/break    断流标记页：标记单元门 + 四点矩阵 + 收字后续成品表
- GET  /api/rxbytes  收字成列页：干净回路字节列 + 断流后有无后续成品表
- POST /api/suite    通关并卷页：波形/综合/邻线/口径对拍四合取
- POST /api/swap     双口径同批样本整份对调
- POST /api/verify   交付总验收（七项硬要求，含冷启动与邻线双读）
"""

from __future__ import annotations

import threading
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from harness import acceptance, policy_store, suite

app = FastAPI(title="串帧", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 所有会编译/仿真/写 data/runs 固定产物的端点串行化，避免并发跑到同一 vvp/log/json。
_RUN_LOCK = threading.Lock()


def _locked(fn):
    with _RUN_LOCK:
        return fn()


def ui_only(payload: dict) -> dict:
    out: dict[str, Any] = {
        "title": payload.get("title") or "",
        "summary": payload.get("summary") or "",
        "lines": list(payload.get("lines") or []),
    }
    if payload.get("table") is not None:
        out["table"] = payload["table"]
    if payload.get("tables"):
        out["tables"] = payload["tables"]
    if payload.get("report"):
        out["report"] = payload["report"]
    if "ok" in payload:
        out["ok"] = bool(payload["ok"])
    for extra in ("marker_gate_ok", "policy"):
        if extra in payload:
            out[extra] = payload[extra]
    return out


class PolicyIn(BaseModel):
    mode: str


@app.get("/api/health")
def health():
    return ui_only(
        {
            "title": "健康",
            "summary": "串帧控制面可用",
            "lines": ["异步成帧观测就绪", f"当前断流口径：{policy_store.active_policy()}"],
            "ok": True,
        }
    )


@app.get("/api/policy")
def api_policy():
    return policy_store.policy_payload()


@app.post("/api/policy")
def api_set_policy(body: PolicyIn):
    try:
        policy_store.set_policy(body.mode, source="api")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return policy_store.policy_payload()


@app.get("/api/catalog")
def api_catalog():
    return ui_only(suite.catalog_view())


@app.post("/api/txwave")
def api_txwave():
    return ui_only(_locked(suite.run_tx_wave))


@app.get("/api/rxbytes")
def api_rxbytes():
    return ui_only(_locked(suite.rx_view))


@app.get("/api/edges")
def api_edges():
    return ui_only(suite.edges_view())


@app.post("/api/parity")
def api_parity():
    return ui_only(_locked(suite.parity_view))


@app.post("/api/baud")
def api_baud():
    return ui_only(_locked(suite.baud_view))


@app.post("/api/break")
def api_break():
    return ui_only(_locked(suite.break_view))


@app.post("/api/swap")
def api_swap():
    return ui_only(_locked(suite.swap_view))


@app.post("/api/verify")
def api_verify():
    report = _locked(acceptance.run_acceptance)
    return ui_only(acceptance._to_ui(report))


@app.get("/api/loop")
def api_loop():
    return ui_only(suite.loop_view())


@app.post("/api/neighbor")
def api_neighbor():
    return ui_only(_locked(suite.neighbor_view))


@app.post("/api/synth")
def api_synth():
    return ui_only(_locked(suite.run_synth))


@app.post("/api/suite")
def api_suite():
    return ui_only(_locked(suite.run_suite))


@app.get("/api/guide")
def api_guide():
    return ui_only(suite.guide_view())
