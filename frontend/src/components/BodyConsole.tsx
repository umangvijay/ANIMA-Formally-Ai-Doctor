import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { api } from "../lib/api"

/* Body Console — the signed-in landing card: personal numbers, today's
   check-in, flagged values and trends. Replaces the marketing card on `/`. */

type Summary = {
  reports: number
  messages: number
  last_report_at: string | null
  latest_abnormal: { parameter: string; value: string; direction: string; plain_language: string }[]
  trends: { parameter: string; from: number; to: number; direction: string }[]
}
type Checkins = { checkins: { day: string; feeling: string }[]; streak: number }

export function BodyConsole({ name }: { name?: string }) {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [checkins, setCheckins] = useState<Checkins | null>(null)
  const [checkedToday, setCheckedToday] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api<Summary>("/api/me/summary").then(setSummary).catch(() => {})
    api<Checkins>("/api/checkins/recent").then((d) => {
      setCheckins(d)
      const today = new Date().toISOString().slice(0, 10)
      const mine = d.checkins.find((c) => c.day === today)
      if (mine) setCheckedToday(mine.feeling)
    }).catch(() => {})
  }, [])

  async function checkin(feeling: string) {
    setBusy(true)
    try {
      await api("/api/checkins", { method: "POST", body: JSON.stringify({ feeling, note: "" }) })
      setCheckedToday(feeling)
      const d = await api<Checkins>("/api/checkins/recent")
      setCheckins(d)
    } catch { /* ignore */ } finally {
      setBusy(false)
    }
  }

  const improved = (summary?.trends || []).filter((t) =>
    t.direction === "down" && /ldl|glucose|hba1c|weight|bp|pressure/i.test(t.parameter)
  )
  const worsened = (summary?.trends || []).filter((t) =>
    t.direction === "down" && /hemoglobin|ferritin|vitamin|iron|hdl/i.test(t.parameter)
  )

  return (
    <div className="hero-card glass-hero compact body-console console-frame">
      <div className="hc-eyebrow"><span className="pulse" /> {name ? `Hello, ${name} · ` : ""}your body console</div>
      <h1>Your body is talking. <em className="accent">We help you listen.</em></h1>

      <div className="row" style={{ gap: 8, flexWrap: "wrap", marginBottom: 4 }}>
        <span className="badge pine"><span className="pulse" /> {summary?.reports ?? 0} report{summary?.reports === 1 ? "" : "s"} on file</span>
        <span className="badge ghost">{summary?.messages ?? 0} questions asked</span>
        {checkins && checkins.streak > 0 && <span className="badge amber">🔥 {checkins.streak}-day streak</span>}
      </div>

      {(summary?.latest_abnormal || []).length > 0 && (
        <div className="mt-2 stack" style={{ gap: 7 }}>
          {(summary!.latest_abnormal).slice(0, 3).map((x, i) => (
            <div key={i} className="spread" style={{ fontSize: "0.92rem", alignItems: "baseline" }}>
              <span><b className="serif" style={{ fontSize: "1.05rem" }}>{x.parameter}</b>{" "}
                <span className="mono small" style={{ color: "var(--amber-ink)" }}>{x.value}</span></span>
              <span className={`badge ${x.direction === "high" ? "clay" : "amber"}`}>{x.direction}</span>
            </div>
          ))}
          <p className="small" style={{ margin: 0 }}>{summary!.latest_abnormal[0].plain_language}</p>
        </div>
      )}

      {improved.length > 0 && (
        <div className="mt-2"><span className="trend-win">🎉 {improved[0].parameter} improved to {improved[0].to}</span></div>
      )}

      <div className="hc-actions">
        <Link to="/app/chat" className="btn primary">Open conversations</Link>
        <Link to="/app/reports" className="btn outline"><span className="pulse" /> Upload report</Link>
        {(summary?.latest_abnormal || []).length > 0 && (
          <Link to="/app/reports" className="btn ghost small" title="Review flagged values">Review flags →</Link>
        )}
      </div>

      <div className="mt-3" style={{ borderTop: "1px dashed var(--hairline-strong)", paddingTop: 14 }}>
        <div className="mono-label" style={{ marginBottom: 8 }}>today's check-in</div>
        <div className="checkin-row">
          {([["better", "🙂 Better"], ["same", "😐 Same"], ["worse", "🙁 Worse"]] as const).map(([v, label]) => (
            <button key={v} className={`checkin-btn ${checkedToday === v ? "on" : ""}`} disabled={busy} onClick={() => checkin(v)}>
              {label}
            </button>
          ))}
        </div>
        {checkedToday && <p className="small mt-1" style={{ margin: "6px 0 0" }}>Logged — see you tomorrow. Streak: {checkins?.streak ?? 0} day(s).</p>}
      </div>

      <div className="module-links">
        {["ascula", "reflex", "cortex", "marrow"].map((id) => (
          <button key={id} className="module-link" onClick={() => {
            window.dispatchEvent(new CustomEvent("vl-zoom-module", { detail: id }))
            window.dispatchEvent(new CustomEvent("vl-open-module", { detail: id }))
          }}>
            {id.toUpperCase()}
          </button>
        ))}
      </div>
      <div className="hc-caption">worsened markers worth watching: {worsened.length ? worsened.map((w) => w.parameter).join(", ") : "none"} · data encrypted</div>
    </div>
  )
}
