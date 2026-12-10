# 串帧（serframe）

异步串行成帧观测底座。主骨：起止位成帧 · 节拍疏密 · 奇偶裁定 · 断流 → 仿真过 ∧ 综合无锁存 ∧ 页面对拍。

```bash
docker compose up -d --build
```

观测 http://127.0.0.1:8000 · API http://127.0.0.1:13000
