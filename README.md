# 串帧（serframe）

异步串行成帧观测底座。主骨：起止位成帧 · 节拍疏密 · 奇偶裁定 · 断流 → 仿真过 ∧ 综合无锁存 ∧ 页面对拍。

仓号 45 已交付**可切换的断流后处理口径**：`整份拒收(allred)` 与 `剔段仍交(cutbad)`
在同一批四点落点（前段/中段/后段/紧贴帧尾 + 无断流对照）上结果截然相反、可整份对调，
选择落盘 `policies/active_break_policy.txt`，冷启动保持；邻线双线程并行读确认未串改；
综合无锁存。完整实现说明与验收证据见 **[断流口径验收.md](断流口径验收.md)**。

```bash
docker compose up -d --build
```

观测 http://127.0.0.1:8000 · API http://127.0.0.1:13000

## 断流口径常用命令

```bash
bash scripts/verify_break_policy.sh          # 一键七项总验收（双口径+对调+冷启动+两门+邻线双读）
bash scripts/run_break_matrix.sh             # 按当前落盘口径跑四点矩阵
bash scripts/run_break_matrix.sh allred      # 临时指定口径（不改落盘）
bash scripts/set_break_policy.sh cutbad      # 切换口径并持久化（allred|cutbad）
python3 -m harness.break_matrix run --both   # 双口径对调判定
```

页面入口：`断流标记`（四点矩阵 + 口径开关 + 双口径对调/总验收按钮）、
`收字成列`（断流后有无后续成品列）、`通关并卷`（四合取 + 卷判明细），三页同口径对齐。
API：`GET/POST /api/policy`、`POST /api/break|swap|verify|suite|rxbytes`。

无 Docker 的本机直跑：API 用 venv 下的 uvicorn，
`PYTHONPATH=/workspace:/workspace/backend /home/node/venv/bin/uvicorn app.main:app --port 13000`；
前端 `cd frontend && npm install && npm run dev`（5173 代理 /api→13000）或 `npm run build`。
用户态 EDA 工具链（iverilog 11 / yosys）由 `scripts/eda_env.sh` 与 `harness/__init__.py` 自动补路径；
标准 Docker 镜像已 apt 安装 iverilog/yosys，该引导为空操作。
