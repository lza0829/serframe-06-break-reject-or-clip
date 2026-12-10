import React, { useCallback, useEffect, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";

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
      {data?.ok === true && <span className="chip ok">本项过关</span>}
      {data?.ok === false && <span className="chip bad">本项未过</span>}
      <h2>{data?.title || title}</h2>
      <p className="summary">{data?.summary || (busy ? "读取中…" : "暂无数据")}</p>
      {!!data?.lines?.length && (
        <ol className="facts">
          {data.lines.map((line, i) => (
            <li key={i}>{line}</li>
          ))}
        </ol>
      )}
      {data?.report && <pre className="memo">{data.report}</pre>}
      {data?.table?.headers && (
        <table>
          <thead>
            <tr>
              {data.table.headers.map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(data.table.rows || []).map((row, i) => (
              <tr key={i}>
                {row.map((cell, j) => (
                  <td key={j}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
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

function Shell({ children }) {
  return (
    <div className="shell">
      <header className="topbrand">
        <h1>串帧</h1>
        <p>异步成帧观测：起止格位、节拍疏密与奇偶裁定合取对拍，页面不展示原始结构包。</p>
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
        <Route path="/rxbytes" element={<Page title="收字成列" path="/api/rxbytes" />} />
        <Route path="/edges" element={<Page title="起止格位" path="/api/edges" />} />
        <Route
          path="/parity"
          element={<Page title="奇偶裁定" path="/api/parity" method="POST" runLabel="跑奇偶" />}
        />
        <Route
          path="/baud"
          element={<Page title="节拍疏密" path="/api/baud" method="POST" runLabel="跑节拍" />}
        />
        <Route
          path="/break"
          element={<Page title="断流标记" path="/api/break" method="POST" runLabel="跑断流" />}
        />
        <Route path="/loop" element={<Page title="回路对读" path="/api/loop" />} />
        <Route
          path="/neighbor"
          element={<Page title="邻线禁串" path="/api/neighbor" method="POST" runLabel="跑邻线" />}
        />
        <Route
          path="/synth"
          element={<Page title="综合晾单" path="/api/synth" method="POST" runLabel="跑综合" />}
        />
        <Route
          path="/suite"
          element={<Page title="通关并卷" path="/api/suite" method="POST" runLabel="跑通关" />}
        />
        <Route path="/guide" element={<Page title="入门说明" path="/api/guide" />} />
      </Routes>
    </Shell>
  );
}
