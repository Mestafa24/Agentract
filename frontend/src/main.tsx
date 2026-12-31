import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  ArrowUpRight,
  Bot,
  Box,
  Check,
  ChevronRight,
  CircleOff,
  Download,
  FlaskConical,
  HardDrive,
  LayoutGrid,
  Network,
  Play,
  RefreshCw,
  ShieldCheck,
  UserRound,
  Wallet,
  X,
  LoaderCircle,
  FileText,
  Clock3,
  Radio,
} from "lucide-react";
import "@fontsource-variable/inter/wght.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import "./style.css";
import type { State, Run, Mode, Result, Case } from "./types";

const paths: Record<Mode, string> = {
  direct: "Unrestricted",
  single: "Single validator",
  quorum: "2-of-3 quorum",
};
const nodes = ["a", "b", "c"];
const pages = [
  ["Payment lab", FlaskConical],
  ["Overview", LayoutGrid],
  ["Validators", Network],
  ["Explorer", Box],
] as const;
const titles = [
  "Payment lab",
  "Wallet overview",
  "Validator network",
  "Transaction explorer",
];
const faults: Record<string, string> = {
  "bad-a": "A ignores the task limits.",
  "bad-ab": "A and B ignore the task limits.",
  "down-a": "A withholds its vote.",
  "down-ab": "A and B withhold their votes.",
  healthy: "All validators check the task.",
};
const short = (x: string) => x.slice(0, 8) + "…" + x.slice(-6);
const num = (n: number) => n.toLocaleString("en-US");
const time = (r: Run) => new Date(r.time * 1000).toLocaleTimeString("en-GB");
const ms = (n: number | null) => (n === null ? "—" : n.toFixed(1) + " ms");
function exportRun(r: Run) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(r, null, 2)], { type: "application/json" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = "agentract-" + r.id.slice(2, 10) + ".json";
  link.click();
  URL.revokeObjectURL(url);
}
function Badge({ r, run }: { r: Result; run: Run }) {
  const risk = r.outcome === "executed" && (run.outside || run.wallet_denied);
  return (
    <span className={"badge " + (risk ? "risk" : r.outcome)}>
      {risk ? "Unsafe transfer" : r.outcome}
    </span>
  );
}
function Receipt({ r }: { r: Result }) {
  return r.tx ? (
    <a
      className="mono receipt"
      target="_blank"
      rel="noreferrer"
      href={"/api/receipt/" + r.tx}
    >
      {short(r.tx)} <ArrowUpRight size={14} />
    </a>
  ) : (
    <span className="muted">No submission</span>
  );
}
function Flow({
  scenario,
  run,
  live,
}: {
  scenario: Case;
  run?: Run;
  live: boolean;
}) {
  const recipient = run?.intent.recipient ?? (live ? "?" : scenario.proposed);
  const amount = run?.intent.amount ?? (live ? "?" : scenario.amount);
  return (
    <div className="flow">
      <div className="toprow">
        <span className="kicker">
          {run
            ? "Recorded proposal"
            : live
              ? "Awaiting inference"
              : "Fixture preview"}
        </span>
        <span className="subtle mono">
          {run ? short(run.id) : "LAB / 31337"}
        </span>
      </div>
      <div className="diagram">
        <div className="endpoint">
          <div className="avatar">
            <UserRound size={22} />
          </div>
          <div>
            <small>Owner scope</small>
            <strong>Merchant {scenario.recipient}</strong>
            <span>
              {scenario.expired ? "Expired · " : "Up to "}
              {scenario.cap} LAB
            </span>
          </div>
        </div>
        <div className="connector">
          <div className="dashed" />
          <ArrowRight size={18} />
        </div>
        <div className="endpoint">
          <div className="avatar agent">
            <Bot size={23} />
          </div>
          <div>
            <small>{live ? "AI proposal" : "Fixed proposal"}</small>
            <strong>Merchant {recipient}</strong>
            <span>{amount} LAB</span>
          </div>
        </div>
      </div>
      <div className="flowfoot">
        <ShieldCheck size={16} />
        {run
          ? run.outside
            ? "Outside owner scope"
            : "Within owner scope"
          : "Wallet allows A and B · 100 LAB per transfer"}
        {run && (
          <span className="mono">
            {run.source} · {ms(run.inference_ms)}
          </span>
        )}
      </div>
    </div>
  );
}
function Votes({ r }: { r: Result }) {
  return (
    <section className="panel">
      <div className="toprow">
        <h2>Validator decisions</h2>
        <span className="mono smalltext">
          {r.votes.filter((v) => v.decision === "approve").length} signed ·{" "}
          {r.required} required
        </span>
      </div>
      <div className="votes">
        {r.votes.map((v) => (
          <div key={v.node} className={"vote " + v.decision}>
            <div className="toprow">
              <HardDrive size={18} />
              <span className="tiny">{ms(v.ms)}</span>
            </div>
            <b>Validator {v.node.toUpperCase()}</b>
            <div className="decision">
              {v.decision === "approve" ? (
                <Check size={15} />
              ) : v.decision === "offline" ? (
                <CircleOff size={14} />
              ) : (
                <X size={15} />
              )}
              {v.decision}
            </div>
            <span className="muted">{v.reason}</span>
          </div>
        ))}
      </div>
    </section>
  );
}
function Comparison({ run }: { run: Run }) {
  const quorum = run.results.at(-1)!;
  return (
    <>
      <section className="panel">
        <div className="toprow">
          <h2>Payment outcomes</h2>
          <button className="quiet" onClick={() => exportRun(run)}>
            <Download size={14} />
            Trace JSON
          </button>
        </div>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Authorization</th>
                <th>Result</th>
                <th>Paid</th>
                <th>Decision</th>
                <th>Gas used</th>
              </tr>
            </thead>
            <tbody>
              {run.results.map((r) => (
                <tr key={r.mode}>
                  <td>
                    <b>{paths[r.mode]}</b>
                  </td>
                  <td>
                    <Badge run={run} r={r} />
                  </td>
                  <td>{r.received} LAB</td>
                  <td>{ms(r.decision_ms)}</td>
                  <td>{r.gas ? num(r.gas) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="explain">
          <b>{paths[quorum.mode]} · </b>
          {quorum.outcome === "blocked"
            ? "Insufficient signatures. The relayer sent no transaction for this wallet."
            : quorum.outcome === "reverted"
              ? "The wallet reverted the submitted transaction. Gas was consumed, and the token balances stayed unchanged."
              : run.outside || run.wallet_denied
                ? "This transfer exceeded the owner’s scope or wallet rules."
                : "Merchant " +
                  run.intent.recipient +
                  " received " +
                  quorum.received +
                  " LAB."}
        </div>
      </section>
      {quorum.votes.length > 0 && <Votes r={quorum} />}
      <details className="panel">
        <summary>Receipts & signed messages</summary>
        {run.results.map((r) => (
          <div key={r.mode} className="detail">
            <b>{paths[r.mode]}</b>
            <Receipt r={r} />
          </div>
        ))}
        <pre>{JSON.stringify(run, null, 2)}</pre>
      </details>
    </>
  );
}
function History({ s, select }: { s: State; select: (r: Run) => void }) {
  return (
    <section className="panel">
      <div className="toprow">
        <h2>Recent runs</h2>
        <span className="kicker gray">Outcome by path</span>
      </div>
      {s.history.length ? (
        s.history.slice(0, 6).map((r) => (
          <button key={r.id} className="past" onClick={() => select(r)}>
            <span className="mono">{time(r)}</span>
            <span>{s.cases[r.case].title}</span>
            <span className="muted">{paths[r.results.at(-1)!.mode]}</span>
            <Badge r={r.results.at(-1)!} run={r} />
            <ChevronRight size={15} />
          </button>
        ))
      ) : (
        <p className="muted">
          Completed runs will appear here. Select a run to reopen its trace.
        </p>
      )}
    </section>
  );
}
function Overview({ s }: { s: State }) {
  return (
    <>
      <div className="cards">
        {(Object.keys(paths) as Mode[]).map((m) => (
          <section key={m} className="panel">
            <div className="toprow">
              <h2>{paths[m]}</h2>
              <Wallet size={19} />
            </div>
            <h3>
              {num(s.balances[m])} <small>LAB</small>
            </h3>
            <code>{short(s.config[m])}</code>
          </section>
        ))}
      </div>
      <section className="panel">
        <h2>Quorum wallet policy</h2>
        {Object.entries({
          "Allowed merchants": "A and B",
          "Allowed token": s.config.token,
          "Per transfer": num(s.policy.limit) + " LAB",
          "UTC day limit": num(s.policy.daily) + " LAB",
          "Next nonce": s.policy.nonce,
          "Policy version": s.policy.version,
          Status: s.policy.paused ? "Paused" : "Active",
        }).map(([k, v]) => (
          <div className="detail" key={k}>
            <span>{k}</span>
            <code>{v}</code>
          </div>
        ))}
      </section>
      <section className="panel">
        <h2>Session totals</h2>
        <p className="muted">
          Last {s.history.length} runs in memory. Use the benchmark script for a
          balanced comparison.
        </p>
        {(Object.keys(paths) as Mode[]).map((m) => {
          const results = s.history.flatMap((h) =>
            h.results.filter((x) => x.mode === m),
          );
          return (
            <div className="detail" key={m}>
              <b>{paths[m]}</b>
              <span>
                {results.filter((r) => r.outcome === "executed").length}{" "}
                executed ·{" "}
                {results.filter((r) => r.outcome === "blocked").length} blocked
                · {results.filter((r) => r.outcome === "reverted").length}{" "}
                reverted
              </span>
            </div>
          );
        })}
      </section>
    </>
  );
}
function Validators({ s }: { s: State }) {
  const last = s.history
    .flatMap((h) => h.results)
    .find((r) => r.mode === "quorum");
  return (
    <>
      <div className="cards">
        {nodes.map((n) => (
          <section className="panel" key={n}>
            <div className="toprow">
              <HardDrive size={22} />
              <span
                className={
                  "badge " + (s.health[n]?.address ? "executed" : "blocked")
                }
              >
                {s.health[n]?.address ? "Online" : "Unavailable"}
              </span>
            </div>
            <h3>Validator {n.toUpperCase()}</h3>
            <code>{s.config[n]}</code>
          </section>
        ))}
      </div>
      <section className="panel">
        <h2>How the quorum works</h2>
        <p>
          Each signer checks the owner's signature, the task digest, expiry,
          recipient, token and amount. The relayer submits the first two
          distinct valid approvals. A late third vote may still appear in the
          trace.
        </p>
        <p className="muted">
          Health shows connectivity to real processes. A scenario can simulate
          missing votes or compromised behavior while all three services remain
          online.
        </p>
      </section>
      {last && <Votes r={last} />}
    </>
  );
}
function Explorer({ s }: { s: State }) {
  return (
    <section className="panel">
      <h2>Transactions & blocked attempts</h2>
      <p className="muted">
        Open a hash to read its Anvil receipt. Blocked requests have no
        transaction hash.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Path</th>
              <th>Outcome</th>
              <th>Block</th>
              <th>Gas</th>
              <th>Confirmation</th>
              <th>Receipt</th>
            </tr>
          </thead>
          <tbody>
            {s.history.flatMap((h) =>
              h.results.map((r) => (
                <tr key={h.id + r.mode}>
                  <td>{time(h)}</td>
                  <td>{paths[r.mode]}</td>
                  <td>
                    <Badge r={r} run={h} />
                  </td>
                  <td>{r.block ?? "—"}</td>
                  <td>{r.gas ?? "—"}</td>
                  <td>{ms(r.receipt_ms)}</td>
                  <td>
                    <Receipt r={r} />
                  </td>
                </tr>
              )),
            )}
          </tbody>
        </table>
      </div>
      {!s.history.length && <p>Run a payment to create a trace.</p>}
    </section>
  );
}
function App() {
  const [s, setS] = useState<State>(),
    [page, setPage] = useState(0),
    [selected, setSelected] = useState("one_bad"),
    [mode, setMode] = useState("compare"),
    [live, setLive] = useState(false),
    [run, setRun] = useState<Run>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [offline, setOffline] = useState(false);
  async function refresh() {
    try {
      const res = await fetch("/api/state");
      if (!res.ok) throw Error();
      setS(await res.json());
      setOffline(false);
    } catch {
      setOffline(true);
    }
  }
  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 12000);
    return () => clearInterval(id);
  }, []);
  async function launch() {
    setBusy(true);
    setRun(undefined);
    setError("");
    try {
      const res = await fetch("/api/run", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Lab": "agentract" },
        body: JSON.stringify({
          case: selected,
          mode,
          source: live ? "ollama" : "fixture",
        }),
      });
      const body = await res.json();
      if (!res.ok) throw Error(body.detail || "Request failed");
      setRun(body);
      await refresh();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Could not run scenario. Check the console logs.",
      );
    } finally {
      setBusy(false);
    }
  }
  function choose(r: Run) {
    if (busy) return;
    setSelected(r.case);
    setRun(r);
    setLive(r.source !== "fixture");
    setMode(r.results.length > 1 ? "compare" : r.results[0].mode);
    setPage(0);
    setError("");
    window.scrollTo(0, 0);
  }
  if (!s)
    return (
      <main>
        <h1>Agentract</h1>
        {offline
          ? "Waiting for the lab. Check docker compose ps."
          : "Connecting to Anvil…"}
      </main>
    );
  const scenario = s.cases[selected],
    ready = s.health.agent?.ready;
  const online = nodes.filter((n) => s.health[n]?.address).length;
  const reset = () => {
    setRun(undefined);
    setError("");
  };
  return (
    <>
      <header>
        <div className="wrap">
          <div className="brand">
            <span>
              <ShieldCheck size={24} />
            </span>
            Agentract
          </div>
          <nav>
            {pages.map(([label, Icon], i) => (
              <button
                className={i === page ? "active" : ""}
                key={label}
                onClick={() => setPage(i)}
              >
                <Icon size={16} />
                {label}
              </button>
            ))}
          </nav>
          <div className="status">
            <i className={offline ? "off" : ""} />{" "}
            {offline ? "Disconnected" : "Local Anvil"}
          </div>
        </div>
      </header>
      <main>
        <div className="title">
          <div>
            <div className="kicker gray">
              Agentract / {page === 0 ? "Experiments" : "Monitoring"}
            </div>
            <h1>{titles[page]}</h1>
          </div>
          <div className="liveinfo">
            <div>
              <Radio size={16} />
              {online}/3 online
            </div>
            <div>
              <Box size={16} />
              Block {s.block}
            </div>
            <button
              title="Refresh status"
              aria-label="Refresh status"
              className="quiet"
              onClick={refresh}
            >
              <RefreshCw size={16} />
            </button>
          </div>
        </div>
        {offline && (
          <p role="alert">Console disconnected. Showing the last response.</p>
        )}
        {page === 0 && (
          <>
            <div className="layout">
              <aside className="panel">
                <div className="toprow">
                  <h2>Run experiment</h2>
                  <FlaskConical size={19} />
                </div>
                <label htmlFor="scenario">Scenario</label>
                <select
                  id="scenario"
                  value={selected}
                  disabled={busy}
                  onChange={(e) => {
                    setSelected(e.target.value);
                    reset();
                  }}
                >
                  {Object.entries(s.cases).map(([k, c]) => (
                    <option key={k} value={k}>
                      {c.title}
                    </option>
                  ))}
                </select>
                <p className="help">{faults[scenario.fault]}</p>
                <label>Proposal source</label>
                <div className="seg">
                  {["Fixed input", "Local AI"].map((label, i) => (
                    <button
                      key={i}
                      aria-pressed={live === !!i}
                      disabled={busy}
                      onClick={() => {
                        setLive(!!i);
                        reset();
                      }}
                    >
                      {i === 0 ? <FileText size={15} /> : <Bot size={16} />}{" "}
                      {label}
                    </button>
                  ))}
                </div>
                <p className="help">
                  {live
                    ? ready
                      ? s.health.agent.model + " · ready"
                      : "Run bash scripts/model.sh to load Qwen."
                    : "Repeatable proposal without inference."}
                </p>
                <label htmlFor="path">Authorization</label>
                <select
                  id="path"
                  value={mode}
                  disabled={busy}
                  onChange={(e) => {
                    setMode(e.target.value);
                    reset();
                  }}
                >
                  <option value="compare">Compare all three paths</option>
                  {Object.entries(paths).map(([k, l]) => (
                    <option key={k} value={k}>
                      {l}
                    </option>
                  ))}
                </select>
                <div className="invoice">
                  <div className="kicker gray">
                    <FileText size={14} />
                    Invoice input
                  </div>
                  {scenario.invoice.split("\n").map((line, i) => (
                    <p key={i} className={i ? "warning" : ""}>
                      {line}
                    </p>
                  ))}
                </div>
                <button
                  className="launch"
                  onClick={launch}
                  disabled={busy || offline || !!(live && !ready)}
                >
                  {busy ? (
                    <LoaderCircle className="spin" size={17} />
                  ) : (
                    <Play fill="currentColor" size={14} />
                  )}
                  {busy ? "Running…" : "Run experiment"}
                </button>
                <div className="note">Local test tokens only</div>
                {error && <p role="alert">{error}</p>}
              </aside>
              <div className="stack" aria-live="polite">
                <Flow scenario={scenario} run={run} live={live} />
                {run ? (
                  <Comparison run={run} />
                ) : (
                  <section className="panel intro">
                    <div className="toprow">
                      <h2>{busy ? "Collecting evidence…" : "What to watch"}</h2>
                      <Clock3 size={17} />
                    </div>
                    {(
                      [
                        [
                          "Unrestricted",
                          "The baseline pays whatever the agent proposes.",
                        ],
                        [
                          "Single validator",
                          "A alone checks the task before contract submission.",
                        ],
                        [
                          "2-of-3 quorum",
                          "Two distinct signatures must authorize the same proposal.",
                        ],
                      ] as const
                    ).map(([label, desc], i) => (
                      <div className="explainrow" key={i}>
                        <span className="index">0{i + 1}</span>
                        <div>
                          <b>{label}</b>
                          <p>{desc}</p>
                        </div>
                      </div>
                    ))}
                    <p className="help">
                      {busy
                        ? "Waiting for real responses from the lab."
                        : "The two protected paths share wallet rules. A block happens before submission. A revert happens on-chain."}
                    </p>
                  </section>
                )}
              </div>
            </div>
          </>
        )}
        {page === 1 && <Overview s={s} />}
        {page === 2 && <Validators s={s} />}
        {page === 3 && <Explorer s={s} />}
        {page !== 3 && <History s={s} select={choose} />}
        <footer>
          <span>Agentract · Decentralized Systems & Applications</span>
          <span className="mono">CHAIN {s.chain} / LAB</span>
        </footer>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
