import { useEffect, useState } from "react"
import { Link, useSearchParams } from "react-router-dom"

export default function VerifyEmail() {
  const [params] = useSearchParams()
  const token = params.get("token") || ""
  const [state, setState] = useState<"busy" | "ok" | "err">("busy")
  const [msg, setMsg] = useState("")

  useEffect(() => {
    if (!token) {
      setState("err")
      setMsg("No verification token in the link.")
      return
    }
    fetch(`/api/auth/verify-email?token=${encodeURIComponent(token)}`)
      .then(async (r) => {
        const d = await r.json()
        if (!r.ok) throw new Error(d?.error?.message || "Verification failed")
        setState("ok")
      })
      .catch((e) => { setState("err"); setMsg(e.message) })
  }, [token])

  return (
    <section className="section center" style={{ minHeight: "70vh", display: "flex", alignItems: "center" }}>
      <div className="wrap" style={{ maxWidth: 440 }}>
        <h1 style={{ fontSize: "clamp(1.8rem, 4vw, 2.6rem)" }}>
          {state === "busy" ? "Verifying…" : state === "ok" ? "Email verified ✓" : "Link expired"}
        </h1>
        <p className="lead mt-2">{state === "err" ? msg : "Your account is fully active. Encrypted history unlocked."}</p>
        <div className="row mt-3" style={{ justifyContent: "center" }}>
          <Link to="/app/chat" className="btn primary large">Open Auscula →</Link>
          {state === "err" && <Link to="/signin" className="btn outline large">Sign in</Link>}
        </div>
      </div>
    </section>
  )
}
