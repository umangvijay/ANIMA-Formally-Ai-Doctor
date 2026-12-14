import { useEffect, useState, useRef } from "react"
import { VitalTrace } from "../../components/ui"
import { api } from "../../lib/api"
import { timeAgo } from "../../lib/hooks"

type SystemStatus = {
  tiers: {
    active_tier: number
    tier_definition: Record<string, string>
    providers: { provider: string; tier: number; available: boolean; breaker_open: boolean; consecutive_failures: number; last_error?: string; model?: string; model_loaded?: boolean }[]
    calls: Record<string, { total: number; ok: number; fail: number }>
    bandit: Record<string, { trials: number; win_rate: number; ewma_reward: number }>
  }
  openfda: { api_key_present: boolean; calls_total: number; calls_ok: number; last_error?: string }
  web_evidence: { last_error?: string; cached_feeds: string[] }
  encryption_key_fingerprint: string
}
type KnowledgeStatus = {
  index: { status: string; phase: string; source: string; chunks_indexed: number; sources_done: number; sources_total: number; last_error?: string }
  vector_count: number
  embedding_backend: { backend: string; model: string; dimension: number }
  sources: { name: string; kind: string; status: string; detail: string; chunk_count: number; ingested_at: string | null }[]
}
type Health = {
  checks: Record<string, unknown>
  healthy: boolean | null
  last_checked?: number | null
  repaired_now: string[]
  events: { component: string; level: string; event: string; detail: string; auto_repaired: boolean; created_at: string }[]
}
type Emerging = { topics: { id: string; title: string; url: string; source: string; novelty: number; first_seen: string }[] }

type Agents = { scope: string; workers: { id: string; label: string; state: string }[]; request_agents: { id: string; state: string; detail: string }[] }
export function Status() {
  const [sys, setSys] = useState<SystemStatus | null>(null)
  const [know, setKnow] = useState<KnowledgeStatus | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [emerging, setEmerging] = useState<Emerging | null>(null)
  const [evals, setEvals] = useState<{ runs: { avg_score: number; created_at: string; tier: string; cases: number }[]; delta_vs_previous: number | null } | null>(null)
  const [agents, setAgents] = useState<Agents | null>(null)
  const [loaded, setLoaded] = useState(false)
  const [error, setError] = useState("")
  const loading = useRef(false)
  const [busy, setBusy] = useState("")

  async function loadAll() {
    if (loading.current) return
    loading.current = true
    api<{ runs: any[]; delta_vs_previous: number | null }>("/api/admin/eval/history")
      .then(setEvals).catch(() => {})
    const [s, k, h, a, e] = await Promise.all([
      api<SystemStatus>("/api/system/status").catch(() => null),
      api<KnowledgeStatus>("/api/knowledge/status").catch(() => null),
      api<Health>("/api/system/health").catch(() => null),
      api<Agents>("/api/system/agents").catch(() => null),
      api<Emerging>("/api/knowledge/emerging").catch(() => null),
    ])
    setSys(s); setKnow(k); setHealth(h); setEmerging(e); setAgents(a); setLoaded(true); loading.current = false
    setError(!s && !k ? "The backend is unavailable. Agent activity cannot be verified." : "")
  }

  useEffect(() => {
    loadAll()
    const t = setInterval(loadAll, 15000)
    return () => clearInterval(t)
  }, [])

  async function action(name: string, fn: () => Promise<unknown>) {
    setBusy(name)
    try {
      await fn()
      await loadAll()
    } catch {
      setError("The action could not be completed. Please retry when the backend is available.")
    } finally {
      setBusy("")
    }
  }

  if (!loaded) return <div className="center" style={{ padding: 60 }}><VitalTrace width={64} height={26} /></div>

  return (
    <div>
      <div className="pagehead">
        <div>
          <h2>Status &amp; knowledge</h2>
          <p className="muted" style={{ margin: "6px 0 0" }}>
            The live internals of Auscula — tiers, index, self-healing and self-evolving loops. Refreshes every 15s.
          </p>
        </div>
        <div className="row">
          <button className="btn outline small" disabled={!!busy} onClick={() => loadAll()}>Refresh</button>
          <button className="btn outline small" disabled={!!busy} onClick={() => action("evolve", () => api("/api/knowledge/evolve", { method: "POST" }))}>
            {busy === "evolve" ? "Evolving…" : "Run evolve now"}
          </button>
          <button className="btn amber small" disabled={!!busy} onClick={() => action("rebuild", () => api("/api/knowledge/rebuild", { method: "POST" }))}>
            {busy === "rebuild" ? "Rebuilding…" : "Rebuild index"}
          </button>
        </div>
      </div>

      {error && <div className="status-notice" role="alert">{error}</div>}
      <section className="card agent-overview" aria-label="Backend agents">
        <div className="spread"><div><span className="mono-label">WORKER TELEMETRY</span><h3>Background agents</h3></div><span className="badge ghost">{agents?.scope || "Status unavailable"}</span></div>
        <div className="grid cols-3">{agents?.workers.map(worker => <div className="worker-card" key={worker.id}><span className={`badge ${worker.state === "running" ? "pine" : "ghost"}`}>{worker.state}</span><h4>{worker.label}</h4><p className="small">{worker.state === "running" ? "Thread alive; task success is reported separately." : worker.state === "disabled" ? "Not scheduled on this API process." : "Configured but the thread is not alive."}</p></div>)}</div>
        {!agents && <p className="muted">No live worker status received. This does not confirm a worker failure.</p>}
        <div className="row mt-2">{agents?.request_agents.map(agent => <span key={agent.id} className="badge ghost" title={agent.detail}>{agent.id} · {agent.state.replaceAll("_", " ")}</span>)}</div>
      </section>
      {/* tier ladder */}
      <div className="card">
        <div className="spread">
          <h3 className="serif" style={{ margin: 0 }}>Intelligence tiers</h3>
          <span className={`badge ${sys?.tiers.active_tier === 1 ? "pine" : sys?.tiers.active_tier === 2 ? "amber" : "ghost"}`}>
            active: tier {sys?.tiers.active_tier}
          </span>
        </div>
        <div className="tierladder mt-2">
          {[1, 2, 3].map((t) => {
            const active = sys?.tiers.active_tier === t
            const providers = sys?.tiers.providers.filter((p) => p.tier === t) || []
            return (
              <div key={t} className={`tier-row ${active ? "active" : ""}`}>
                <div className="tnum">T{t}</div>
                <div>
                  <b>{sys?.tiers.tier_definition[String(t)]}</b>
                  <div className="small">
                    {providers.map((p) => (
                      <span key={p.provider} className="row" style={{ gap: 6, display: "inline-flex", marginRight: 14 }}>
                        <span className={`pulse ${p.available && !p.breaker_open ? "" : "off"}`} style={{ background: p.available && !p.breaker_open ? undefined : "var(--clay)" }} />
                        {p.provider}
                        {p.model ? ` · ${p.model}` : ""}
                        {p.breaker_open && " · breaker open"}
                      </span>
                    ))}
                  </div>
                </div>
                <span className={`badge ${active ? "pine" : "ghost"}`}>{active ? "serving" : "standby"}</span>
              </div>
            )
          })}
        </div>
        <div className="grid cols-3 mt-2">
          {Object.entries(sys?.tiers.bandit || {}).map(([arm, st]) => (
            <div key={arm} className="kv" style={{ display: "block", border: "1px solid var(--hairline)", borderRadius: 10, padding: "10px 14px" }}>
              <b style={{ textTransform: "capitalize" }}>{arm}</b>
              <div className="small">win rate {(st.win_rate * 100).toFixed(0)}% · {st.trials} trials · reward {st.ewma_reward.toFixed(2)}</div>
            </div>
          ))}
        </div>
        <p className="small mt-1">The bandit is the reinforcement-learned routing policy — it decides which provider answers each type of question, and learns from outcomes and your feedback.</p>
      </div>

      <div className="grid cols-2 mt-2">
        {/* knowledge index */}
        <div className="card">
          <h3 className="serif" style={{ marginTop: 0 }}>Knowledge index</h3>
          <div className="kv"><b>Build status</b><span className="val">{know?.index.status} {know?.index.phase && know.index.status === "building" ? `(${know.index.phase})` : ""}</span></div>
          <div className="kv"><b>Chunks in vector store</b><span className="val">{know?.vector_count}</span></div>
          <div className="kv"><b>Embedding backend</b><span className="val">{know?.embedding_backend.backend} · {know?.embedding_backend.model}</span></div>
          {know?.index.status === "building" && (
            <div className="small mt-1">Source {know.index.sources_done}/{know.index.sources_total} · {know.index.chunks_indexed} chunks indexed so far</div>
          )}
          <div className="stack mt-1" style={{ gap: 6 }}>
            {(know?.sources || []).map((s) => (
              <div key={s.name} className="spread" style={{ borderBottom: "1px dashed var(--hairline)", paddingBottom: 6 }}>
                <span style={{ fontSize: "0.9rem" }}>
                  <span className={`badge ${s.status === "ok" ? "sage" : s.status === "failed" ? "clay" : "amber"}`}>{s.status}</span> {s.name}
                </span>
                <span className="small">{s.detail}</span>
              </div>
            ))}
          </div>
        </div>

        {/* self-heal */}
        <div className="card">
          <h3 className="serif" style={{ marginTop: 0 }}>Self-healing monitor</h3>
          <div className="spread mb-2">
            <span className={`badge ${health?.healthy == null ? "ghost" : health.healthy ? "sage" : "clay"}`}>
              {health?.healthy == null ? "awaiting monitor check" : health.healthy ? "last check passed" : "attention needed"}
            </span>
            {health?.repaired_now?.length ? <span className="badge amber">{health.repaired_now.length} repairs this cycle</span> : null}
          </div>
          {Object.entries(health?.checks || {}).map(([k, v]) => (
            <div key={k} className="kv"><b>{k.replace(/_/g, " ")}</b><span className="val">{typeof v === "object" ? JSON.stringify(v) : String(v)}</span></div>
          ))}
          <div className="mt-2 small" style={{ letterSpacing: "0.1em", textTransform: "uppercase", fontWeight: 800 }}>Recent events</div>
          <div style={{ maxHeight: 260, overflowY: "auto" }}>
            {(health?.events || []).slice(0, 12).map((e, i) => (
              <div key={i} className="event">
                <span className={`lvl ${e.level}`}>{e.level}</span>
                <div>
                  <b>{e.event}</b> <span className="small">· {e.component} · {timeAgo(e.created_at)}</span>
                  {e.auto_repaired && <span className="badge sage" style={{ marginLeft: 6 }}>auto-repaired</span>}
                  {e.detail && <div className="small">{e.detail}</div>}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* emerging topics */}
        <div className="card">
          <h3 className="serif" style={{ marginTop: 0 }}>Emerging topics <span className="small">(self-evolving loop)</span></h3>
          {emerging?.topics?.length ? (
            <div className="stack" style={{ gap: 8 }}>
              {emerging.topics.slice(0, 8).map((t) => (
                <div key={t.id} style={{ borderBottom: "1px dashed var(--hairline)", paddingBottom: 8 }}>
                  <a href={t.url} target="_blank" rel="noopener noreferrer" style={{ fontSize: "0.9rem", fontWeight: 600 }}>
                    <span className={`src ${t.source}`} style={{ fontSize: "0.68rem", fontWeight: 800, textTransform: "uppercase", marginRight: 8 }}>{t.source}</span>
                    {t.title}
                  </a>
                  <div className="small">novelty {(t.novelty * 100).toFixed(0)}% · {timeAgo(t.first_seen)}</div>
                </div>
              ))}
            </div>
          ) : (
            <p className="small">No novel topics flagged yet. The loop sweeps WHO, CDC, PubMed and OpenFDA every {6} hours and flags items too different from anything indexed.</p>
          )}
        </div>

        {/* live services */}
        <div className="card">
          <h3 className="serif" style={{ marginTop: 0 }}>Live evidence services</h3>
          <div className="kv"><b>OpenFDA</b><span className="val">{sys?.openfda.api_key_present ? "keyed" : "unkeyed (rate-limited)"} · {sys?.openfda.calls_ok}/{sys?.openfda.calls_total} ok</span></div>
          {sys?.openfda.last_error && <div className="kv"><b>OpenFDA last error</b><span className="val">{sys.openfda.last_error}</span></div>}
          <div className="kv"><b>Web feeds cached</b><span className="val">{sys?.web_evidence.cached_feeds?.join(", ") || "none yet"}</span></div>
          {sys?.web_evidence.last_error && <div className="kv"><b>Feeds last error</b><span className="val">{sys.web_evidence.last_error}</span></div>}
          <div className="kv"><b>Encryption key</b><span className="val mono">…{sys?.encryption_key_fingerprint}</span></div>
          <p className="small mt-1">Key fingerprint lets you verify the master key without exposing it. Rotate MASTER_ENCRYPTION_KEY in .env to change it.</p>
        </div>

        {evals && evals.runs.length > 0 && (
          <div className="card glass-up" style={{ gridColumn: "1 / -1" }}>
            <div className="spread">
              <h3 className="serif" style={{ margin: 0 }}>AI quality trend</h3>
              <span className={`badge ${evals.delta_vs_previous !== null && evals.delta_vs_previous >= 0 ? "sage" : "amber"}`}>
                {evals.delta_vs_previous !== null ? `${evals.delta_vs_previous >= 0 ? "+" : ""}${evals.delta_vs_previous.toFixed(3)} vs last run` : `${evals.runs.length} runs`}
              </span>
            </div>
            <div className="row mt-2" style={{ gap: 6, alignItems: "flex-end", flexWrap: "wrap" }}>
              {[...evals.runs].reverse().slice(-24).map((r, i) => (
                <div key={i} title={`${r.avg_score} · tier ${r.tier} · ${new Date(r.created_at).toLocaleString()}`}
                  style={{ width: 14, height: `${Math.max(6, Math.min(64, r.avg_score * 64))}px`, background: "var(--pine)", borderRadius: 3, opacity: 0.35 + 0.65 * r.avg_score }} />
              ))}
            </div>
            <p className="small mt-1" style={{ margin: 0 }}>
              Nightly regression suite over the golden case set — triage correctness, groundedness and
              citation discipline. This is how the self-improving loop proves it is improving.
            </p>
          </div>
        )}
      </div>
    </div>
  )
}

export default Status
