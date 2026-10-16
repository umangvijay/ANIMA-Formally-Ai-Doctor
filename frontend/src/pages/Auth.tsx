import { useEffect, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { Aurora, Icon, Logo } from "../components/ui"
import { auth } from "../lib/api"

/* SSO return: the backend redirects back with a base64 token pair in the
   fragment (#oidc=...). Parse it once and sign the user in. */
function consumeOidcReturn() {
  const hash = window.location.hash
  if (hash.startsWith("#oidc=")) {
    try {
      const payload = JSON.parse(atob(decodeURIComponent(hash.slice(6))))
      localStorage.setItem("vl_at", payload.access_token)
      localStorage.setItem("vl_rt", payload.refresh_token)
      localStorage.setItem("vl_user", JSON.stringify(payload.user))
      window.location.hash = ""
      window.location.href = "/app/chat"
    } catch { /* ignore malformed return */ }
  } else if (hash.startsWith("#oidc_error=")) {
    window.location.hash = ""
  }
}

export default function Auth({ mode }: { mode: "signin" | "signup" }) {
  const nav = useNavigate()
  const [tab, setTab] = useState<"signin" | "signup">(mode)
  const [form, setForm] = useState({ full_name: "", email: "", password: "" })
  const [error, setError] = useState("")
  const [msg, setMsg] = useState("")
  const [busy, setBusy] = useState(false)

  useEffect(() => { consumeOidcReturn() }, [])

  async function startSso() {
    try {
      const r = await fetch("/api/auth/oidc/login")
      const d = await r.json()
      if (d?.url) window.location.href = d.url
      else setError("SSO is not configured on this deployment.")
    } catch { setError("SSO is not available right now.") }
  }

  function switchTab(next: "signin" | "signup") {
    setTab(next)
    setError("")
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    if (tab === "signup" && form.password.length < 8) {
      setError("Password needs at least 8 characters.")
      return
    }
    setBusy(true)
    setError("")
    try {
      if (tab === "signup") {
        await auth.signup(form.email, form.password, form.full_name)
      } else {
        await auth.login(form.email, form.password)
      }
      nav("/app/chat")
    } catch (err: any) {
      setError(err?.message || "Something went wrong")
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="auth-aurora-wrap" style={{ minHeight: "calc(100vh - var(--nav-h))", display: "flex", alignItems: "center", justifyContent: "center", position: "relative", overflow: "hidden", padding: "40px 20px" }}>
      <Aurora />
      <div className={`auth-grid ${tab === "signup" ? "is-signup" : ""}`} style={tab === "signin" ? { gridTemplateColumns: "1fr", maxWidth: 470 } : undefined}>
        <div className="glass-strong" style={{ padding: "36px 38px 30px", position: "relative", animation: "riseIn 0.5s ease both", borderRadius: 20, margin: 0 }}>
          <div className="row" style={{ gap: 10, marginBottom: 8 }}>
            <Logo size={38} />
            <span className="serif" style={{ fontSize: "1.5rem", fontWeight: 620 }}>
              Auscula<span style={{ color: "var(--amber)" }}> Vedastra</span>
            </span>
          </div>

          <div className={`auth-tabs ${tab === "signup" ? "right" : ""}`}>
            <div className="slider" />
            <button type="button" className={`tab ${tab === "signin" ? "on" : ""}`} onClick={() => switchTab("signin")}>
              Sign in
            </button>
            <button type="button" className={`tab ${tab === "signup" ? "on" : ""}`} onClick={() => switchTab("signup")}>
              Create account
            </button>
          </div>

          {tab === "signin" ? (
            <>
              <h1 style={{ fontSize: "1.7rem", margin: "0 0 4px" }}>Welcome back</h1>
              <p className="muted" style={{ fontSize: "0.95rem" }}>
                Pick up where you left off.{" "}
                <a
                  href="#forgot"
                  onClick={async (e) => {
                    e.preventDefault()
                    if (!form.email) { setError("Type your email above first, then click reset."); return }
                    setBusy(true)
                    try {
                      const r = await fetch("/api/auth/forgot-password", {
                        method: "POST", headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ email: form.email }),
                      })
                      const d = await r.json()
                      setError("")
                      setMsg(d.message || "Reset link sent if the account exists.")
                    } catch { setMsg("Could not send a reset link right now.") } finally { setBusy(false) }
                  }}
                >
                  Forgot password?
                </a>
              </p>
              <div className="row mt-1" style={{ gap: 6 }}>
                <span className="badge sage"><span className="pulse" /> session resumes instantly</span>
              </div>
            </>
          ) : (
            <>
              <h1 style={{ fontSize: "1.7rem", margin: "0 0 4px" }}>Start listening to your body</h1>
              <p className="muted" style={{ fontSize: "0.95rem" }}>Encrypted history, trend tracking, live evidence — free forever.</p>
              <div className="row mt-1" style={{ gap: 6 }}>
                <span className="badge amber">no card needed</span>
                <span className="badge ghost">50 chats + 5 reports / month free</span>
              </div>
            </>
          )}

          <form onSubmit={submit} className="mt-2">
            {tab === "signup" && (
              <div className="field">
                <label htmlFor="a-name">Name</label>
                <input id="a-name" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
              </div>
            )}
            <div className="field">
              <label htmlFor="a-email">Email</label>
              <input id="a-email" type="email" required autoFocus value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </div>
            <div className="field">
              <label htmlFor="a-pass">Password</label>
              <input id="a-pass" type="password" required minLength={8} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
              {tab === "signup" && (
                <div className="small mt-1" style={{ marginTop: 6 }}>At least 8 characters. Hashed with bcrypt — we can't read it.</div>
              )}
            </div>
            {error && <p className="form-error">{error}</p>}
            {msg && <p className="form-ok">{msg}</p>}
          <button className="btn primary large" style={{ width: "100%" }} disabled={busy}>
            {busy ? "…" : tab === "signin" ? "Sign in" : "Create free account"}
          </button>
        </form>

        <div className="row" style={{ justifyContent: "center", marginTop: 12 }}>
          <button className="btn ghost small" onClick={startSso} title="Single sign-on (OIDC)">
            <Icon name="lock" size={13} /> Continue with SSO
          </button>
        </div>

          {tab === "signup" && (
            <p className="small mt-2">
              By creating an account you accept that Auscula is an informational AI system, not medical advice.
            </p>
          )}
          <p className="muted mt-2" style={{ fontSize: "0.9rem" }}>
            {tab === "signin" ? (
              <>New here? <a href="#create" onClick={(e) => { e.preventDefault(); switchTab("signup") }}><b>Create a free account</b></a></>
            ) : (
              <>Already have an account? <a href="#signin" onClick={(e) => { e.preventDefault(); switchTab("signin") }}><b>Sign in</b></a></>
            )}
          </p>
          <div className="row mt-1 small" style={{ gap: 8 }}>
            <Icon name="lock" size={13} /> JWT auth · AES-256-GCM encrypted data
            <Link to="/" style={{ marginLeft: "auto" }}>← Back to site</Link>
          </div>
        </div>

        {/* benefits panel — only on the get-started page */}
        {tab === "signup" && (
          <div className="why-panel" style={{ animation: "riseIn 0.6s 0.12s ease both" }}>
            <span className="mono-label">why people join</span>
            <ul>
              <li>
                <span className="wp-dot pulse" />
                <span><b>Any report, decoded.</b> Blood panels, X-rays, discharge summaries — values extracted deterministically, then explained against your own history.</span>
              </li>
              <li>
                <span className="wp-dot pulse amber" />
                <span><b>Cited, live evidence.</b> WHO, CDC, PubMed and OpenFDA pulled per question — every claim traceable, nothing canned.</span>
              </li>
              <li>
                <span className="wp-dot pulse" />
                <span><b>Honest triage.</b> Clear "see a doctor when…" triggers instead of false reassurance — emergencies bypass the AI entirely.</span>
              </li>
              <li>
                <span className="wp-dot pulse amber" />
                <span><b>Private by construction.</b> AES-256-GCM field encryption, export or delete everything anytime.</span>
              </li>
            </ul>
            <div className="small" style={{ marginTop: 14, borderTop: "1px dashed var(--hairline-strong)", paddingTop: 10 }}>
              Free plan keeps working even with zero API keys — the Tier 3 engine answers from the local index.
            </div>
          </div>
        )}
      </div>
    </section>
  )
}
