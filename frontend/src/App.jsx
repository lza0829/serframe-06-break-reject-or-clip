import React, { useCallback, useEffect, useState } from "react";
import { Link, NavLink, Route, Routes } from "react-router-dom";

async function api(path, opts) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.summary || data.detail || res.statusText);
  return data;
}

// 顶栏横排芯片：避开纹深左栏 / 场序右侧索引 / 热格顶栏步骤条用名
const NAV = [
  ["/", "线册首页"],
  ["/txwave", "发沿线拍"],
  ["/rxbytes", "收字成列"],
  ["/edges", "起止格位"],
  ["/parity", "奇偶裁定"],
  ["/baud", "节拍疏密"],
  ["/break", "断流标记"],
  ["/loop", "回路对读"],
  ["/neighbor", "邻线禁串"],
  ["/synth", "综合晾单"],
  ["/suite", "通关并卷"],
  ["/guide", "入门说明"],
];

const FALLBACK_MODES = [
  { key: "allred", label: "整份拒收", axes: "break_halt + batch_allred", rule: "断流一旦成立，后续不得再产出任何合法接收字节成品，通关并卷判灭。" },
  { key: "cutbad", label: "剔段仍交", axes: "break_clip + batch_cutbad", rule: "断流区间不计入接收字节；断流结束后的合法帧照常交出，通关并卷不整份判灭。" },
];

// 让对拍结论在表里一眼分出红绿（只给状态词上色，不改数据）。
function cellClass(value) {
  const s = String(value ?? "");
  if (/判灭|未过|有误|失败|异常|串改|未亮|缺少|不一致/.test(s)) return "cell-bad";
  if (/通过|一致|对调一致|成卷|亮$|OK|齐$|分开|绿/.test(s)) return "cell-ok";
  return "";
}

function DataTable({ table, caption }) {
  if (!table?.headers) return null;
  return (
    <div className="table-wrap">
      {caption ? <h3 className="table-caption">{caption}</h3> : null}
      <table>
        <thead>
          <tr>
            {table.headers.map((h, i) => (
              <th key={i}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {(table.rows || []).map((row, i) => (
            <tr key={i}>
              {row.map((cell, j) => (
                <td key={j} className={cellClass(cell)}>
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Panel({ title, data, err, busy, onRefresh, extra }) {
  return (
    <section className="panel">
      <div className="panel-tools">
        {onRefresh && (
          <button type="button" disabled={busy} onClick={onRefresh}>
            {busy ? "处理中…" : "刷新"}
          </button>
        )}
        {extra}
      </div>
      {err && <p className="err">{err}</p>}
      {data?.ok === true && <span className="chip ok">本项对拍过关</span>}
      {data?.ok === false && <span className="chip bad">本项未过</span>}
      <h2>{data?.title || title}</h2>
      <p className="summary">
        {data?.summary || (busy ? "执行中，编译与仿真可能需要数十秒…" : "暂无数据")}
      </p>
      {!!data?.lines?.length && (
        <ol className="facts">
          {data.lines.map((line, i) => (
            <li key={i}>{line}</li>
          ))}
        </ol>
      )}
      {data?.report && <pre className="memo">{data.report}</pre>}
      <DataTable table={data?.table} />
      {(data?.tables || []).map((t, i) => (
        <DataTable key={i} table={t} caption={t.caption} />
      ))}
    </section>
  );
}

function useUi(path, method = "GET") {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    setBusy(true);
    setErr("");
    try {
      const d = await api(path, method === "POST" ? { method: "POST", body: "{}" } : undefined);
      setData(d);
    } catch (e) {
      setErr(String(e.message || e));
    } finally {
      setBusy(false);
    }
  }, [path, method]);
  useEffect(() => {
    if (method === "GET") load();
  }, [load, method]);
  return { data, err, busy, load };
}

// 断流后处理口径开关：GET /api/policy + POST /api/policy，选择落盘、冷启动保持。
function PolicyBar({ onChanged }) {
  const [pol, setPol] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const reload = useCallback(async () => {
    try {
      setPol(await api("/api/policy"));
    } catch (e) {
      setErr(String(e.message || e));
    }
  }, []);
  useEffect(() => {
    reload();
  }, [reload]);

  const switchTo = async (mode) => {
    if (busy) return;
    setBusy(true);
    setErr("");
    try {
      const p = await api("/api/policy", {
        method: "POST",
        body: JSON.stringify({ mode }),
      });
      setPol(p);
      await onChanged?.();
    } catch (e) {
      setErr(String(e.message || e));
    } finally {
      setBusy(false);
    }
  };

  const modes = pol?.modes?.length ? pol.modes : FALLBACK_MODES;
  const activeRule = modes.find((m) => m.key === pol?.active)?.rule;
  return (
    <section className="panel policybar">
      <div className="policy-head">
        <strong>断流后处理口径</strong>
        <span className="policy-file">
          选择落盘 {pol?.file || "policies/active_break_policy.txt"}
          {pol?.env_override ? `；当前环境覆盖 ${pol.env_override}` : ""}
          {pol ? `；冷启动读取=${pol.persisted}` : ""}
        </span>
      </div>
      <div className="seg" role="group" aria-label="断流后处理口径">
        {modes.map((m) => (
          <button
            key={m.key}
            type="button"
            className={pol?.active === m.key ? "seg-btn active" : "seg-btn"}
            disabled={busy}
            onClick={() => switchTo(m.key)}
            title={m.tagline || m.rule}
          >
            <span className="seg-label">{m.label}</span>
            <span className="seg-axes">{m.axes}</span>
          </button>
        ))}
      </div>
      {activeRule && <p className="policy-rule">{activeRule}</p>}
      {busy && <p className="policy-busy">正在切换口径、写入持久化文件并刷新本页对拍…</p>}
      {err && <p className="err">{err}</p>}
    </section>
  );
}

function Page({ title, path, method = "GET", runLabel }) {
  const { data, err, busy, load } = useUi(path, method);
  return (
    <Panel
      title={title}
      data={data}
      err={err}
      busy={busy}
      onRefresh={method === "GET" ? load : undefined}
      extra={
        method === "POST" ? (
          <button type="button" disabled={busy} onClick={load}>
            {busy ? "执行中…" : runLabel || "执行"}
          </button>
        ) : null
      }
    />
  );
}

function RxPage() {
  const { data, err, busy, load } = useUi("/api/rxbytes", "GET");
  return (
    <>
      <PolicyBar onChanged={load} />
      <Panel title="收字成列" data={data} err={err} busy={busy} onRefresh={load} />
    </>
  );
}

function BreakPage() {
  const { data, err, busy, load } = useUi("/api/break", "POST");
  const [swap, setSwap] = useState(null);
  const [swapBusy, setSwapBusy] = useState(false);
  const [swapErr, setSwapErr] = useState("");
  const [verify, setVerify] = useState(null);
  const [verifyBusy, setVerifyBusy] = useState(false);
  const [verifyErr, setVerifyErr] = useState("");

  // 进入页面即按当前持久化口径跑四点矩阵，避免首屏空表。
  useEffect(() => {
    load();
  }, [load]);

  const runSwap = async () => {
    setSwapBusy(true);
    setSwapErr("");
    setSwap(null);
    try {
      setSwap(await api("/api/swap", { method: "POST" }));
    } catch (e) {
      setSwapErr(String(e.message || e));
    } finally {
      setSwapBusy(false);
    }
  };

  const runVerify = async () => {
    setVerifyBusy(true);
    setVerifyErr("");
    setVerify(null);
    try {
      setVerify(await api("/api/verify", { method: "POST" }));
    } catch (e) {
      setVerifyErr(String(e.message || e));
    } finally {
      setVerifyBusy(false);
    }
  };

  return (
    <>
      <PolicyBar onChanged={load} />
      <Panel title="断流标记" data={data} err={err} busy={busy} onRefresh={load} />
      <section className="panel actions">
        <h2>双口径对拍与交付验收</h2>
        <p className="summary">
          「双口径整份对调」用同一编译产物跑两种口径，逐点对比断流后后续成品；「一键总验收」另跑回路波形门、
          断流标记门、综合无锁存门、邻线双线程并行读、冷启动持久化，共七项硬要求（约数分钟，完成后自动还原默认口径）。
        </p>
        <div className="panel-tools action-buttons">
          <button type="button" disabled={swapBusy} onClick={runSwap}>
            {swapBusy ? "双口径对调执行中…" : "双口径整份对调"}
          </button>
          <button type="button" className="ghost" disabled={verifyBusy} onClick={runVerify}>
            {verifyBusy ? "总验收执行中（约数分钟）…" : "一键总验收（七项门禁）"}
          </button>
        </div>
        {swapErr && <p className="err">{swapErr}</p>}
        {verifyErr && <p className="err">{verifyErr}</p>}
      </section>
      {swap && <Panel data={swap} />}
      {verify && <Panel data={verify} />}
    </>
  );
}

function SuitePage() {
  const { data, err, busy, load } = useUi("/api/suite", "POST");
  useEffect(() => {
    load();
  }, [load]);
  return (
    <>
      <PolicyBar onChanged={load} />
      <Panel
        title="通关并卷"
        data={data}
        err={err}
        busy={busy}
        onRefresh={load}
        extra={
          <Link className="btnlink" to="/break">
            去断流标记页对拍
          </Link>
        }
      />
    </>
  );
}

function Shell({ children }) {
  return (
    <div className="shell">
      <header className="topbrand">
        <h1>串帧</h1>
        <p>异步成帧观测：起止格位、节拍疏密与奇偶裁定合取对拍；断流后处理口径可切换、可持久化，三处页面对拍一致才算通关。</p>
      </header>
      <nav className="chipnav">
        {NAV.map(([to, label]) => (
          <NavLink key={to} to={to} end={to === "/"}>
            {label}
          </NavLink>
        ))}
      </nav>
      <main>{children}</main>
    </div>
  );
}

export default function App() {
  return (
    <Shell>
      <Routes>
        <Route path="/" element={<Page title="线册首页" path="/api/catalog" />} />
        <Route
          path="/txwave"
          element={<Page title="发沿线拍" path="/api/txwave" method="POST" runLabel="跑发沿" />}
        />
        <Route path="/rxbytes" element={<RxPage />} />
        <Route path="/edges" element={<Page title="起止格位" path="/api/edges" />} />
        <Route
          path="/parity"
          element={<Page title="奇偶裁定" path="/api/parity" method="POST" runLabel="跑奇偶" />}
        />
        <Route
          path="/baud"
          element={<Page title="节拍疏密" path="/api/baud" method="POST" runLabel="跑节拍" />}
        />
        <Route path="/break" element={<BreakPage />} />
        <Route path="/loop" element={<Page title="回路对读" path="/api/loop" />} />
        <Route
          path="/neighbor"
          element={<Page title="邻线禁串" path="/api/neighbor" method="POST" runLabel="跑邻线" />}
        />
        <Route
          path="/synth"
          element={<Page title="综合晾单" path="/api/synth" method="POST" runLabel="跑综合" />}
        />
        <Route path="/suite" element={<SuitePage />} />
        <Route path="/guide" element={<Page title="入门说明" path="/api/guide" />} />
      </Routes>
    </Shell>
  );
}
