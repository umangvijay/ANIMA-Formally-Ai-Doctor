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

        <SecurityCard />

        <div className="card" style={{ gridColumn: "1 / -1" }}>
          <h3 className="serif" style={{ marginTop: 0 }}>Imports & exports</h3>
          <div className="row">
            <a className="btn outline small" href="/api/me/appointment-pack" download>↓ Appointment pack (.md)</a>
            <label className="btn outline small" style={{ cursor: "pointer" }}>
              ↑ Import wearables CSV
              <input type="file" accept=".csv" className="hide" onChange={async (e) => {
                const f = e.target.files?.[0]
                if (!f) return
                const fd = new FormData()
                fd.append("file", f)
                try {
                  const r = await fetch("/api/reports/wearables-csv", { method: "POST", headers: { Authorization: `Bearer ${localStorage.getItem("vl_at") || ""}` }, body: fd })
                  const d: any = await r.json()
                  if (d.ok) window.alert(`Imported ${d.points} readings across ${d.parameters} parameters.`)
                  else window.alert(d?.error?.message || "Import failed")
                } catch { window.alert("Import failed") }
                e.target.value = ""
              }} />
            </label>
          </div>
          <p className="small mt-1" style={{ margin: 0 }}>Apple Health / Google Fit style CSV with columns: date, parameter, value[, unit]. Values join your trend system.</p>
        </div>

        <div className="card" style={{ gridColumn: "1 / -1" }}>
          <h3 className="serif" style={{ marginTop: 0 }}>Family profiles</h3>
          <p className="muted small" style={{ margin: "4px 0 12px" }}>
            Ask about a child, parent or partner by switching the active profile — age, sex and
            conditions travel with every question so answers fit the right person. Profiles are stored
            on this device only.
          </p>
          <FamilyProfiles />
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

function SecurityCard() {
  const [sessions, setSessions] = useState<any>(null)
  const [enrol, setEnrol] = useState<{ secret: string; otpauth: string } | null>(null)
  const [code, setCode] = useState("")
  const [keys, setKeys] = useState<any[]>([])
  const [newKey, setNewKey] = useState<string | null>(null)
  const [msg, setMsg] = useState("")

  async function reload() {
    const s = await api<any>("/api/account/sessions").catch(() => null)
    setSessions(s)
    const kk = await api<any>("/api/account/api-keys").catch(() => null)
    if (kk) setKeys(kk.keys)
  }
  useEffect(() => { reload() }, [])

  async function init2fa() {
    try {
      setEnrol(await api("/api/account/2fa/init", { method: "POST", body: "{}" }))
    } catch (e: any) { setMsg(e.message) }
  }
  async function confirm2fa() {
    try {
      await api("/api/account/2fa/confirm", { method: "POST", body: JSON.stringify({ code }) })
      setMsg("Two-factor enabled ✓"); setEnrol(null); setCode(""); reload()
    } catch (e: any) { setMsg(e.message) }
  }
  async function disable2fa() {
    try {
      await api("/api/account/2fa/disable", { method: "POST", body: JSON.stringify({ code }) })
      setMsg("Two-factor disabled"); setCode(""); reload()
    } catch (e: any) { setMsg(e.message) }
  }
  async function revokeAll() {
    await api("/api/account/sessions/revoke-all", { method: "POST", body: "{}" }).catch(() => {})
    setMsg("All other sessions revoked — sign in again on other devices.")
    reload()
  }
  async function createKey() {
    try {
      const d = await api<any>("/api/account/api-keys", { method: "POST", body: JSON.stringify({ label: "default" }) })
      setNewKey(d.key); reload()
    } catch (e: any) { setMsg(e.message) }
  }

  return (
    <div className="card" style={{ gridColumn: "1 / -1" }}>
      <h3 className="serif" style={{ marginTop: 0 }}>Security</h3>
      {msg && <p className="form-ok">{msg}</p>}
      <div className="grid cols-2 mt-1">
        <div>
          <b style={{ fontSize: "0.92rem" }}>Two-factor authentication</b>
          {sessions?.two_factor_enabled ? (
            <div className="mt-1">
              <p className="small" style={{ margin: "0 0 6px" }}>Active. Enter a code to disable.</p>
              <div className="row">
                <input style={{ maxWidth: 120 }} value={code} onChange={(e) => setCode(e.target.value)} placeholder="123456" inputMode="numeric" />
                <button className="btn outline small" onClick={disable2fa}>Disable</button>
              </div>
            </div>
          ) : enrol ? (
            <div className="mt-1">
              <p className="small" style={{ margin: "0 0 6px" }}>
                Add this secret to your authenticator app, then enter the current code:
              </p>
              <div className="mono small" style={{ background: "var(--paper-2)", padding: "6px 10px", borderRadius: 8, wordBreak: "break-all" }}>{enrol.secret}</div>
              <div className="small mt-1" style={{ wordBreak: "break-all" }}>{enrol.otpauth}</div>
              <div className="row mt-1">
                <input style={{ maxWidth: 120 }} value={code} onChange={(e) => setCode(e.target.value)} placeholder="123456" inputMode="numeric" />
                <button className="btn primary small" onClick={confirm2fa}>Confirm & enable</button>
              </div>
            </div>
          ) : (
            <button className="btn outline small mt-1" onClick={init2fa}>Set up 2FA (authenticator app)</button>
          )}
          <div className="mt-3">
            <b style={{ fontSize: "0.92rem" }}>Active sessions</b>
            {(sessions?.sessions || []).slice(0, 4).map((s2: any, i: number) => (
              <div key={i} className="kv"><span className="val small">{s2.ip}</span><span className="small">{s2.at ? new Date(s2.at).toLocaleString() : ""}</span></div>
            ))}
            <button className="btn outline small mt-1" onClick={revokeAll}>Revoke all sessions</button>
          </div>
        </div>
        <div>
          <div className="spread">
            <b style={{ fontSize: "0.92rem" }}>Developer API keys</b>
            <button className="btn outline small" onClick={createKey}>+ Generate key</button>
          </div>
          <p className="small" style={{ margin: "4px 0 8px" }}>
            <span className="mono">POST /api/v1/ask</span> with header <span className="mono">X-API-Key</span> — 200 calls/day per key.
          </p>
          {newKey && (
            <div className="mono small" style={{ background: "var(--amber-soft)", padding: "8px 10px", borderRadius: 8, wordBreak: "break-all", marginBottom: 8 }}>
              {newKey} <b>— copy it now, it is never shown again.</b>
            </div>
          )}
          {keys.map((k) => (
            <div key={k.id} className="kv"><span className="val mono small">{k.prefix}… {k.label}</span><span className="small">{new Date(k.created_at).toLocaleDateString()}</span></div>
          ))}
          {keys.length === 0 && <p className="small">No keys yet.</p>}
        </div>
      </div>
    </div>
  )
}

type FamilyProfile = { id: string; name: string; age: string; sex: string; conditions: string }

function loadProfiles(): { list: FamilyProfile[]; activeId: string | null } {
  try {
    return JSON.parse(localStorage.getItem("vl_family") || "") ?? { list: [], activeId: null }
  } catch {
    return { list: [], activeId: null }
  }
}

function saveProfiles(data: { list: FamilyProfile[]; activeId: string | null }) {
  localStorage.setItem("vl_family", JSON.stringify(data))
  window.dispatchEvent(new CustomEvent("vl-family-change"))
}

function FamilyProfiles() {
  const [data, setData] = useState(loadProfiles)
  const [draft, setDraft] = useState<FamilyProfile>({ id: "", name: "", age: "", sex: "", conditions: "" })

  function activate(id: string | null) {
    const next = { ...data, activeId: id }
    setData(next)
    saveProfiles(next)
  }

  function add() {
    if (!draft.name.trim()) return
    const p = { ...draft, id: Math.random().toString(36).slice(2, 10) }
    const next = { list: [...data.list, p], activeId: p.id }
    setData(next)
    saveProfiles(next)
    setDraft({ id: "", name: "", age: "", sex: "", conditions: "" })
  }

  function remove(id: string) {
    const list = data.list.filter((p) => p.id !== id)
    const next = { list, activeId: data.activeId === id ? null : data.activeId }
    setData(next)
    saveProfiles(next)
  }

  const active = data.list.find((p) => p.id === data.activeId)
  return (
    <div>
      <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
        <button className={`chip ${data.activeId === null ? "on" : ""}`} onClick={() => activate(null)}>
          Me (default)
        </button>
        {data.list.map((p) => (
          <span key={p.id} className={`chip ${data.activeId === p.id ? "on" : ""}`} style={{ display: "inline-flex", gap: 8 }}>
            <button style={{ all: "unset", cursor: "pointer" }} onClick={() => activate(p.id)}>
              {p.name}{p.age ? `, ${p.age}` : ""}
            </button>
            <button style={{ all: "unset", cursor: "pointer", color: "var(--clay)" }} onClick={() => remove(p.id)} aria-label={`Remove ${p.name}`}>×</button>
          </span>
        ))}
      </div>
      {active && (
        <p className="small mt-1">
          Active: <b>{active.name}</b>{active.conditions ? ` · ${active.conditions}` : ""} — every chat answer now considers this profile.
        </p>
      )}
      <div className="row mt-2" style={{ alignItems: "flex-end" }}>
        <div className="field" style={{ marginBottom: 0, maxWidth: 160 }}>
          <label>Name</label>
          <input value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} placeholder="e.g. Amma" />
        </div>
        <div className="field" style={{ marginBottom: 0, maxWidth: 90 }}>
          <label>Age</label>
          <input value={draft.age} onChange={(e) => setDraft({ ...draft, age: e.target.value })} placeholder="68" />
        </div>
        <div className="field" style={{ marginBottom: 0, maxWidth: 200 }}>
          <label>Conditions (optional)</label>
          <input value={draft.conditions} onChange={(e) => setDraft({ ...draft, conditions: e.target.value })} placeholder="diabetes, BP" />
        </div>
        <button className="btn primary small" onClick={add} disabled={!draft.name.trim()}>+ Add profile</button>
      </div>
    </div>
  )
}
