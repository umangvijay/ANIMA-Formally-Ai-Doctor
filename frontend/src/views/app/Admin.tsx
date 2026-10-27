import { useEffect, useState } from "react"
import { api } from "../../lib/api"

/* Admin console — the operating desk for everything the enterprise layer
   exposes: AI quality trend, self-training, retrieval tuning, plan limits,
   knowledge ops and the SOC2-style audit export. Admin-only (guarded below). */

type EvalRun = { id: string; avg_score: number; cases: number; tier: string; created_at: string }
type TrainingRun = { id: string; pairs: number; status: string; eval_before: number | null; eval_after: number | null; created_at: string }
type Plans = Record<string, [number, number]>
type Retrieval = { mmr_lambda?: number; knowledge_boost?: Record<string, number>; dataset_floor?: number; k?: number }

export default function Admin() {
  const [evals, setEvals] = useState<{ runs: EvalRun[]; delta_vs_previous: number | null } | null>(null)
  const [training, setTraining] = useState<TrainingRun[] | null>(null)
  const [plans, setPlans] = useState<Plans | null>(null)
  const [retrieval, setRetrieval] = useState<Retrieval | null>(null)
  const [busy, setBusy] = useState("")
  const [note, setNote] = useState("")

  useEffect(() => { reload() }, [])

  async function reload() {
    const [e, t, s] = await Promise.all([
      api<{ runs: EvalRun[]; delta_vs_previous: number | null }>("/api/admin/eval/history").catch(() => null),
      api<{ runs: TrainingRun[] }>("/api/admin/training").catch(() => null),
      api<{ plan_limits: Plans; retrieval_params: Retrieval }>("/api/admin/settings").catch(() => null),
    ])
    if (e) setEvals(e)
    if (t) setTraining(t.runs)
    if (s) { setPlans(s.plan_limits); setRetrieval(s.retrieval_params) }
  }

  async function action(label: string, fn: () => Promise<any>) {
    setBusy(label)
    setNote("")
    try {
      const r = await fn()
      setNote(`${label}: ${JSON.stringify(r).slice(0, 140)}`)
      await reload()
    } catch (e: any) {
      setNote(`${label} failed: ${e.message}`)
    } finally {
      setBusy("")
    }
  }

  async function savePlans() {
    if (!plans) return
    await action("Plan limits saved", () => api("/api/admin/settings", { method: "PUT", body: JSON.stringify({ plan_limits: plans }) }))
  }

  return (
    <div>
      <div className="pagehead">
        <div>
          <h2>Admin console</h2>
          <p className="muted" style={{ margin: "6px 0 0" }}>
            AI quality, self-training, retrieval tuning, plan limits, knowledge and audit — the operating desk.
          </p>
        </div>
        {note && <span className="badge amber" style={{ maxWidth: 420, whiteSpace: "normal" }}>{note}</span>}
      </div>

      <div className="grid cols-2">
        {/* AI quality */}
        <div className="card glass-up">
          <div className="spread">
            <h3 className="serif" style={{ margin: 0 }}>AI quality</h3>
            <button className="btn primary small" disabled={busy !== ""} onClick={() => action("Eval suite", () => api("/api/admin/eval/run", { method: "POST", body: "{}" }))}>
              {busy === "Eval suite" ? "running…" : "Run suite now"}
            </button>
          </div>
          {evals && evals.runs.length > 0 ? (
            <>
              <div className="row mt-2" style={{ gap: 5, alignItems: "flex-end", height: 70 }}>
                {[...evals.runs].reverse().slice(-30).map((r, i) => (
                  <div key={i} title={`${r.avg_score} · tier ${r.tier} · ${new Date(r.created_at).toLocaleString()}`}
                    style={{ flex: 1, height: `${Math.max(6, Math.min(64, r.avg_score * 64))}px`, background: "var(--pine)", borderRadius: 3, opacity: 0.35 + 0.65 * r.avg_score }} />
                ))}
              </div>
              <div className="spread mt-1">
                <span className="small">latest {evals.runs[0]?.avg_score} over {evals.runs[0]?.cases} cases</span>
                {evals.delta_vs_previous !== null && (
                  <span className={`badge ${evals.delta_vs_previous >= 0 ? "sage" : "clay"}`}>
                    {evals.delta_vs_previous >= 0 ? "+" : ""}{evals.delta_vs_previous} vs previous
                  </span>
                )}
              </div>
            </>
          ) : <p className="small mt-2">No runs yet — run the suite to start the trend.</p>}
        </div>

        {/* Self-training */}
        <div className="card glass-up">
          <div className="spread">
            <h3 className="serif" style={{ margin: 0 }}>Self-training</h3>
            <button className="btn outline small" disabled={busy !== ""} onClick={() => action("Training prep", () => api("/api/admin/train", { method: "POST", body: "{}" }))}>
              {busy === "Training prep" ? "preparing…" : "Prepare run"}
            </button>
          </div>
          <p className="small mt-1" style={{ margin: 0 }}>
            Builds an SFT dataset from 👍-rated answers, runs the LoRA pipeline (or writes a launch script),
            and registers the result only if the eval gate passes.
          </p>
          <div className="stack mt-2" style={{ gap: 4 }}>
            {(training || []).slice(0, 5).map((r) => (
              <div key={r.id} className="kv">
                <b>{r.status}</b>
                <span className="val small">{r.pairs} pairs · {r.eval_before ?? "—"} → {r.eval_after ?? "—"} · {new Date(r.created_at).toLocaleDateString()}</span>
              </div>
            ))}
            {training && training.length === 0 && <p className="small">No training runs yet.</p>}
          </div>
        </div>

        {/* Retrieval tuning */}
        <div className="card glass-up">
          <div className="spread">
            <h3 className="serif" style={{ margin: 0 }}>Retrieval tuning</h3>
            <button className="btn outline small" disabled={busy !== ""} onClick={() => action("Retrieval tuned", () => api("/api/admin/tune", { method: "POST", body: "{}" }))}>
              {busy === "Retrieval tuned" ? "tuning…" : "Re-tune"}
            </button>
          </div>
          {retrieval && (
            <div className="kv mt-2"><b>MMR λ</b><span className="val">{retrieval.mmr_lambda ?? "0.82 (default)"}</span></div>
          )}
          {retrieval?.knowledge_boost && (
            <div className="kv"><b>kind boosts</b><span className="val mono small">{JSON.stringify(retrieval.knowledge_boost)}</span></div>
          )}
          <p className="small mt-1" style={{ margin: 0 }}>
            Grid-searches parameters against the golden set and keeps the winner in the DB — every worker
            serves with it within 30s.
          </p>
        </div>

        {/* Plan limits */}
        <div className="card glass-up">
          <div className="spread">
            <h3 className="serif" style={{ margin: 0 }}>Plan limits</h3>
            <button className="btn primary small" disabled={!plans || busy !== ""} onClick={savePlans}>Save</button>
          </div>
          {plans && (
            <table className="param-table mt-2">
              <thead><tr><th>Plan</th><th>Chats/day</th><th>Reports/day</th></tr></thead>
              <tbody>
                {Object.entries(plans).map(([plan, limits]) => (
                  <tr key={plan}>
                    <td>{plan}</td>
                    <td><input style={{ width: 90, padding: "4px 8px" }} type="number" value={limits[0]}
                      onChange={(e) => setPlans({ ...plans, [plan]: [Number(e.target.value), limits[1]] })} /></td>
                    <td><input style={{ width: 90, padding: "4px 8px" }} type="number" value={limits[1]}
                      onChange={(e) => setPlans({ ...plans, [plan]: [limits[0], Number(e.target.value)] })} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        {/* Knowledge ops */}
        <div className="card glass-up">
          <h3 className="serif" style={{ marginTop: 0 }}>Knowledge ops</h3>
          <div className="row">
            <button className="btn outline small" disabled={busy !== ""} onClick={() => action("Index rebuild", () => api("/api/knowledge/rebuild", { method: "POST", body: "{}" }))}>Rebuild index</button>
            <button className="btn outline small" disabled={busy !== ""} onClick={() => action("Evolution sweep", () => api("/api/knowledge/evolve", { method: "POST", body: "{}" }))}>Evolve now</button>
          </div>
          <p className="small mt-1" style={{ margin: 0 }}>
            Rebuild re-ingests every source; evolve sweeps WHO, CDC, PubMed, ClinicalTrials.gov and FDA live.
          </p>
        </div>

        {/* Ops & audit */}
        <div className="card glass-up">
          <h3 className="serif" style={{ marginTop: 0 }}>Ops &amp; audit</h3>
          <a className="btn outline small" href="/api/admin/audit/export" download>↓ Audit export (CSV)</a>
          <p className="small mt-1" style={{ margin: 0 }}>
            Audit log, health events and the eval trend as CSV — the SOC2 evidence artifact.
          </p>
        </div>
      </div>
    </div>
  )
}
