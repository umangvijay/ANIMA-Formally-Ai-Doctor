import { useState } from "react"
import { Link, useSearchParams } from "react-router-dom"

export default function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get("token") || ""
  const [pw, setPw] = useState("")
  const [state, setState] = useState<"idle" | "busy" | "ok" | "err">("idle")
  const [msg, setMsg] = useState("")

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setState("busy")
    try {
      const r = await fetch("/api/auth/reset-password", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, new_password: pw }),
      })
      const d = await r.json()
      if (!r.ok) throw new Error(d?.error?.message || "Reset failed")
      setState("ok")
      setMsg(d.message || "Password updated.")
    } catch (err: any) {
      setState("err")
      setMsg(err.message)
    }
  }

  return (
    <section className="section center" style={{ minHeight: "70vh", display: "flex", alignItems: "center" }}>
      <div className="wrap" style={{ maxWidth: 440 }}>
        {state === "ok" ? (
          <>
            <h1 style={{ fontSize: "clamp(1.8rem, 4vw, 2.4rem)" }}>Password updated ✓</h1>
            <p className="lead mt-2">All old sessions were revoked. Sign in with your new password.</p>
            <Link to="/signin" className="btn primary large mt-2">Sign in →</Link>
          </>
        ) : (
          <form className="card" onSubmit={submit} style={{ textAlign: "left" }}>
            <h2 style={{ marginTop: 0 }}>Choose a new password</h2>
            {(!token || state === "err") && msg && <p className="form-error">{msg || "This reset link is invalid or expired."}</p>}
            <div className="field mt-2">
              <label htmlFor="rp">New password (8+ characters)</label>
              <input id="rp" type="password" required minLength={8} value={pw} onChange={(e) => setPw(e.target.value)} />
            </div>
            <button className="btn primary" style={{ width: "100%" }} disabled={state === "busy" || !token}>
              {state === "busy" ? "…" : "Update password"}
            </button>
            <p className="small mt-2"><Link to="/signin">← Back to sign in</Link></p>
          </form>
        )}
      </div>
    </section>
  )
}
