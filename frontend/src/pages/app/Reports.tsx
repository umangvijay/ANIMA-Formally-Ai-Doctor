import { useEffect, useRef, useState } from "react"
import { TriageBadge, TierBadge, VitalTrace } from "../../components/ui"
import { api } from "../../lib/api"
import { md, timeAgo } from "../../lib/hooks"

type Param = { name: string; value: number; unit: string; ref: string; status: string; source?: string }
type Analysis = {
  kind: string
  headline: string
  summary_md: string
  abnormal_focus: { parameter: string; value: string; direction: string; plain_language: string; possible_context?: string }[]
  stable_wins: string[]
  trends: { parameter: string; from: string; to: string; direction: string; note: string }[]
  parameters: Param[]
  possible_next_steps: string[]
  questions_for_doctor: string[]
  vision?: any
  urgency: string
  confidence: number
  evidence: { title: string; url: string; source: string }[]
  model: { provider?: string; tier?: number; routing_reason?: string; total_latency_ms?: number }
  disclaimer: string
}
type ReportSummary = {
  id: string
  filename: string
  kind: string
  size_bytes: number
  created_at: string
  parameters: Param[]
}

export function Reports() {
  const [reports, setReports] = useState<ReportSummary[]>([])
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState("")
  const [active, setActive] = useState<{ report: ReportSummary; analysis: Analysis | null } | null>(null)
  const [error, setError] = useState("")
  const [dragOver, setDragOver] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    load()
  }, [])

  async function load() {
    try {
      const d = await api<{ reports: ReportSummary[] }>("/api/reports")
      setReports(d.reports)
    } catch { /* ignore */ }
  }

  async function upload(file: File) {
    setBusy(true)
    setError("")
    setActive(null)
    try {
      const fd = new FormData()
      fd.append("file", file)
      if (note.trim()) fd.append("note", note.trim())
      const d = await api<{ report: ReportSummary; analysis: Analysis }>("/api/reports/analyze", {
        method: "POST",
        body: fd,
      })
      setActive(d)
      await load()
    } catch (e: any) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  async function openReport(id: string) {
    setError("")
    try {
      const d = await api<{ report: ReportSummary; analysis: Analysis | null }>(`/api/reports/${id}`)
      setActive(d)
    } catch (e: any) {
      setError(e.message)
    }
  }

  return (
    <div>
      <div className="pagehead">
        <div>
          <h2>Report analysis</h2>
          <p className="muted" style={{ margin: "6px 0 0" }}>
            Blood panels, radiology, pathology, discharge summaries — PDF, DOCX, CSV, text or a photo.
          </p>
        </div>
      </div>

      <div
        className={`dropzone ${dragOver ? "over" : ""}`}
        onClick={() => fileRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragOver(false)
          const f = e.dataTransfer.files?.[0]
          if (f) upload(f)
        }}
      >
        <input
          ref={fileRef}
          type="file"
          className="hide"
          accept=".pdf,.txt,.md,.csv,.docx,.png,.jpg,.jpeg,.webp,.bmp,.tif,.tiff,.json,.xml"
          onChange={(e) => {
            const f = e.target.files?.[0]
            if (f) upload(f)
            e.target.value = ""
          }}
        />
        {busy ? (
          <div className="stage" style={{ justifyContent: "center" }}>
            <VitalTrace /> Reading your report — extraction, history trends, live evidence, then AI interpretation…
          </div>
        ) : (
          <>
            <div style={{ fontSize: 34 }}>🗂️</div>
            <div className="big serif">Drop a report here, or click to choose</div>
            <p className="small">Up to 25 MB · images are read by the vision tier when available</p>
            <div className="field" style={{ maxWidth: 420, margin: "14px auto 0" }} onClick={(e) => e.stopPropagation()}>
              <input
                placeholder="Optional note for context — e.g. 'follow-up from March, on iron supplements'"
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
            </div>
          </>
        )}
      </div>
      {error && <p className="form-error mt-1">{error}</p>}

      {active && <AnalysisView data={active} />}

      {reports.length > 0 && (
        <>
          <hr className="dotrule" />
          <h3 className="serif">Your reports ({reports.length})</h3>
          <div className="stack mt-1">
            {reports.map((r) => (
              <button
                key={r.id}
                onClick={() => openReport(r.id)}
                className="card hoverable"
                style={{ textAlign: "left", cursor: "pointer", width: "100%", padding: "18px 22px" }}
              >
                <div className="spread">
                  <div className="row" style={{ gap: 12 }}>
                    <span className="badge pine">{r.kind.replace(/_/g, " ")}</span>
                    <b>{r.filename}</b>
                    <span className="small">{Math.round(r.size_bytes / 1024)} KB</span>
                  </div>
                  <span className="small">{timeAgo(r.created_at)}</span>
                </div>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

function AnalysisView({ data }: { data: { report: ReportSummary; analysis: Analysis | null } }) {
  const { report, analysis } = data
  const params = analysis?.parameters?.length ? analysis.parameters : report.parameters || []
  return (
    <div className="mt-3 stack">
      {analysis && (
        <div className="card">
          <div className="spread">
            <div className="row" style={{ gap: 10 }}>
              <span className="badge pine">{analysis.kind.replace(/_/g, " ")}</span>
              <TriageBadge urgency={analysis.urgency} />
              {analysis.model && <TierBadge model={analysis.model} />}
            </div>
            <span className="small">
              {analysis.confidence ? `${Math.round(analysis.confidence * 100)}% confidence` : ""}{" "}
              {analysis.model?.total_latency_ms ? `· ${(analysis.model.total_latency_ms / 1000).toFixed(1)}s` : ""}
            </span>
          </div>
          {analysis.headline && <h3 className="serif mt-2" style={{ fontSize: "1.35rem" }}>{analysis.headline}</h3>}
          {analysis.summary_md && <div className="md" dangerouslySetInnerHTML={{ __html: md(analysis.summary_md) }} />}

          {analysis.abnormal_focus?.length > 0 && (
            <>
              <h4 className="mt-2" style={{ color: "var(--clay)", letterSpacing: "0.06em", textTransform: "uppercase", fontSize: "0.8rem" }}>
                Worth discussing with your doctor
              </h4>
              <div className="stack" style={{ gap: 10 }}>
                {analysis.abnormal_focus.map((a, i) => (
                  <div key={i} className="card flat" style={{ borderColor: "var(--clay-soft)", background: "#fdf6f2", padding: 16 }}>
                    <b>{a.parameter}</b> <span className="badge clay">{a.direction}</span>
                    {a.value && <span className="mono" style={{ marginLeft: 8 }}>{a.value}</span>}
                    <p className="muted" style={{ margin: "6px 0 0", fontSize: "0.93rem" }}>{a.plain_language}</p>
                    {a.possible_context && <p className="small" style={{ margin: "4px 0 0" }}>{a.possible_context}</p>}
                  </div>
                ))}
              </div>
            </>
          )}

          {analysis.trends?.length > 0 && (
            <>
              <h4 className="mt-2" style={{ color: "var(--amber)", letterSpacing: "0.06em", textTransform: "uppercase", fontSize: "0.8rem" }}>
                Trends vs your history
              </h4>
              <ul style={{ paddingLeft: 20 }} className="muted">
                {analysis.trends.map((t, i) => (
                  <li key={i}><b>{t.parameter}</b> {t.from} → {t.to} — {t.direction}. {t.note}</li>
                ))}
              </ul>
            </>
          )}

          {analysis.stable_wins?.length > 0 && (
            <>
              <h4 className="mt-2" style={{ color: "var(--sage)", letterSpacing: "0.06em", textTransform: "uppercase", fontSize: "0.8rem" }}>
                Looking good
              </h4>
              <div className="row">
                {analysis.stable_wins.map((s, i) => <span key={i} className="badge sage">{s}</span>)}
              </div>
            </>
          )}

          {analysis.questions_for_doctor?.length > 0 && (
            <>
              <h4 className="mt-2" style={{ letterSpacing: "0.06em", textTransform: "uppercase", fontSize: "0.8rem" }}>
                Questions to bring to your appointment
              </h4>
              <ul style={{ paddingLeft: 20 }} className="muted">
                {analysis.questions_for_doctor.map((q, i) => <li key={i}>{q}</li>)}
              </ul>
            </>
          )}

          {analysis.vision && analysis.vision.observations?.length > 0 && (
            <>
              <h4 className="mt-2" style={{ letterSpacing: "0.06em", textTransform: "uppercase", fontSize: "0.8rem" }}>
                Vision findings ({analysis.vision.image_type})
              </h4>
              <ul style={{ paddingLeft: 20 }} className="muted">
                {analysis.vision.observations.map((o: string, i: number) => <li key={i}>{o}</li>)}
              </ul>
              {analysis.vision.caveat && <p className="small" style={{ fontStyle: "italic" }}>{analysis.vision.caveat}</p>}
            </>
          )}

          {analysis.evidence?.length > 0 && (
            <p className="small mt-2">
              Grounded in: {analysis.evidence.slice(0, 3).map((e, i) => (
                <span key={i}>{i > 0 && ", "}{e.url ? <a href={e.url} target="_blank" rel="noopener noreferrer">{e.title || e.source}</a> : e.title || e.source}</span>
              ))}
            </p>
          )}
          <div className="disclaimer-note mt-2">{analysis.disclaimer}</div>
        </div>
      )}

      {params.length > 0 && (
        <div className="card flat">
          <h3 className="serif" style={{ marginTop: 0 }}>Extracted parameters ({params.length})</h3>
          <table className="param-table">
            <thead>
              <tr><th>Parameter</th><th>Value</th><th>Reference</th><th>Status</th></tr>
            </thead>
            <tbody>
              {params.map((p, i) => (
                <tr key={i}>
                  <td>{p.name}{p.source === "ai" && <span className="badge amber" style={{ marginLeft: 8 }}>AI</span>}</td>
                  <td className="num">{p.value} {p.unit}</td>
                  <td className="small">{p.ref}</td>
                  <td><span className={`status-pill ${p.status}`}>{p.status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

export default Reports
