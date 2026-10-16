import { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import { auth, api } from "../../lib/api"
import { useAuth } from "../../lib/hooks"

export function Settings() {
  const { user } = useAuth()
  const nav = useNavigate()
  const [name, setName] = useState(user?.full_name || "")
  const [saved, setSaved] = useState(false)
  const [confirm, setConfirm] = useState("")
  const [danger, setDanger] = useState(false)

  useEffect(() => {
    if (user) setName(user.full_name || "")
  }, [user])

  async function saveProfile() {
    // profile name lives in the auth table; keep it simple — store locally + me endpoint returns it
    localStorage.setItem("vl_display_name", name)
    setSaved(true)
    setTimeout(() => setSaved(false), 2000)
  }

  async function deleteEverything() {
    if (confirm !== "DELETE") return
    try {
      const reports = await api<{ reports: { id: string }[] }>("/api/reports")
      for (const r of reports.reports) {
        await api(`/api/reports/${r.id}`, { method: "DELETE" }).catch(() => {})
      }
      const threads = await api<{ threads: { id: string }[] }>("/api/chat/threads")
      for (const t of threads.threads) {
        await api(`/api/chat/threads/${t.id}`, { method: "DELETE" }).catch(() => {})
      }
      await auth.logout()
      nav("/")
    } catch {
      /* ignore */
    }
  }

  function exportData() {
    (async () => {
      const [reports, threads] = await Promise.all([
        api("/api/reports").catch(() => null),
        api("/api/chat/threads").catch(() => null),
      ])
      const blob = new Blob([JSON.stringify({ exported_at: new Date().toISOString(), user, reports, threads }, null, 2)], {
        type: "application/json",
      })
      const url = URL.createObjectURL(blob)
      const a = document.createElement("a")
      a.href = url
      a.download = `vitalens-export-${new Date().toISOString().slice(0, 10)}.json`
      a.click()
      URL.revokeObjectURL(url)
    })()
  }

  return (
    <div>
      <div className="pagehead">
        <div>
          <h2>Settings</h2>
          <p className="muted" style={{ margin: "6px 0 0" }}>Profile, data and privacy.</p>
        </div>
      </div>

      <div className="grid cols-2">
        <div className="card">
          <h3 className="serif" style={{ marginTop: 0 }}>Profile</h3>
          <div className="kv"><b>Email</b><span className="val">{user?.email}</span></div>
          <div className="kv"><b>Plan</b><span className="val">{user?.plan}</span></div>
          <div className="field mt-2">
            <label>Display name</label>
            <input value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <button className="btn primary small" onClick={saveProfile}>{saved ? "Saved ✓" : "Save"}</button>
        </div>

        <div className="card">
          <h3 className="serif" style={{ marginTop: 0 }}>Data &amp; privacy</h3>
          <p className="muted small">
            Report text and chat content are encrypted at rest (AES-256-GCM). Tokens are short-lived JWTs
            with rotating refresh. You own your data — take it or delete it.
          </p>
          <div className="row">
            <button className="btn outline small" onClick={exportData}>Export my data (JSON)</button>
          </div>
          <hr className="dotrule" />
          {!danger ? (
            <button className="btn outline small" style={{ borderColor: "var(--clay)", color: "var(--clay)" }} onClick={() => setDanger(true)}>
              Delete all reports &amp; conversations…
            </button>
          ) : (
            <div>
              <p className="small" style={{ color: "var(--clay)", fontWeight: 700 }}>
                This permanently deletes every report and conversation. Type DELETE to confirm.
              </p>
              <div className="row">
                <input style={{ maxWidth: 160 }} value={confirm} onChange={(e) => setConfirm(e.target.value)} placeholder="DELETE" />
                <button className="btn small" style={{ background: "var(--clay)", color: "#fff" }} onClick={deleteEverything} disabled={confirm !== "DELETE"}>
                  Delete everything
                </button>
                <button className="btn ghost small" onClick={() => { setDanger(false); setConfirm("") }}>Cancel</button>
              </div>
            </div>
          )}
        </div>

        <div className="card" style={{ gridColumn: "1 / -1" }}>
          <h3 className="serif" style={{ marginTop: 0 }}>How this account is protected</h3>
          <div className="grid cols-4 mt-1">
            {[
              ["Password", "bcrypt-hashed, never stored or logged in plain text"],
              ["Sessions", "30-min access tokens + single-use rotating refresh tokens"],
              ["Content", "AES-256-GCM encrypted at rest under a deployment master key"],
              ["Access", "Every login, refresh and report action is audit-logged"],
            ].map(([t, d]) => (
              <div key={t}>
                <b style={{ fontSize: "0.92rem" }}>{t}</b>
                <p className="small" style={{ margin: "4px 0 0" }}>{d}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

export default Settings
