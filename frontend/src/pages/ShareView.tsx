import { useEffect, useState } from "react"
import { useParams } from "react-router-dom"

/* Public, read-only view of a shared report (expiring link). No auth. */
type Shared = {
  filename: string
  kind: string
  created_at: string | null
  analysis: any
  parameters: { name: string; value: number; unit: string; ref: string; status: string }[]
  note: string
}

export default function ShareView() {
  const { token } = useParams()
  const [data, setData] = useState<Shared | null>(null)
  const [error, setError] = useState("")

  useEffect(() => {
    fetch(`/api/share/${token}`)
      .then(async (r) => {
        if (!r.ok) {
          const d = await r.json().catch(() => null)
          throw new Error(d?.error?.message || "This link has expired.")
        }
        return r.json()
      })
      .then(setData)
      .catch((e) => setError(e.message))
  }, [token])

  return (
    <section className="section">
      <div className="wrap" style={{ maxWidth: 860 }}>
        <span className="eyebrow">Shared report · read-only</span>
        {error && <div className="disclaimer-note">{error}</div>}
        {!error && !data && <p className="muted">Loading…</p>}
        {data && (
          <>
            <h1 style={{ fontSize: "clamp(1.6rem, 3.4vw, 2.4rem)" }}>{data.filename}</h1>
            <p className="small">
              {data.kind.replace(/_/g, " ")} · {data.created_at ? new Date(data.created_at).toLocaleString() : ""}
            </p>
            {data.analysis?.headline && <h3 className="serif mt-2">{data.analysis.headline}</h3>}
            {data.analysis?.summary_md && (
              <div className="card glass-up mt-2"><div className="md" dangerouslySetInnerHTML={{ __html: renderSafe(data.analysis.summary_md) }} /></div>
            )}
            {data.analysis?.abnormal_focus?.length > 0 && (
              <>
                <h3 className="serif mt-3">Flagged values</h3>
                <div className="stack mt-1">
                  {data.analysis.abnormal_focus.map((x: any, i: number) => (
                    <div key={i} className="card flat" style={{ padding: 14 }}>
                      <b>{x.parameter}</b> <span className="badge clay">{x.direction}</span> <span className="mono">{x.value}</span>
                      <p className="small" style={{ margin: "4px 0 0" }}>{x.plain_language}</p>
                    </div>
                  ))}
                </div>
              </>
            )}
            {data.parameters?.length > 0 && (
              <>
                <h3 className="serif mt-3">Parameters ({data.parameters.length})</h3>
                <table className="param-table mt-1">
                  <thead><tr><th>Parameter</th><th>Value</th><th>Reference</th><th>Status</th></tr></thead>
                  <tbody>
                    {data.parameters.map((p, i) => (
                      <tr key={i}>
                        <td>{p.name}</td><td className="num">{p.value} {p.unit}</td>
                        <td className="small">{p.ref}</td>
                        <td><span className={`status-pill ${p.status}`}>{p.status}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
            <div className="disclaimer-note mt-3">{data.note}</div>
          </>
        )}
      </div>
    </section>
  )
}

/* minimal escaped-markdown renderer for the shared view */
function renderSafe(src: string): string {
  const esc = src.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  return esc
    .replace(/^### (.*)$/gm, "<h3>$1</h3>")
    .replace(/^## (.*)$/gm, "<h2>$1</h2>")
    .replace(/^# (.*)$/gm, "<h1>$1</h1>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/^[-*] (.*)$/gm, "<li>$1</li>")
    .split(/\n{2,}/)
    .map((b) => (/^<(h\d|ul)/.test(b.trim()) ? b : b.trim() ? `<p>${b}</p>` : ""))
    .join("\n")
}
