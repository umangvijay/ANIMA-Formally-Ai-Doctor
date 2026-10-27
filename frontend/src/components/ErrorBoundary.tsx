import { Component, type ReactNode } from "react"
import { Logo } from "./ui"

export class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null }

  static getDerivedStateFromError(error: Error) {
    try { localStorage.setItem("vl_crash", (error.stack || String(error)).slice(0, 2000)) } catch {}
    return { error }
  }

  componentDidCatch(error: Error) {
    // surfaced by Sentry when configured; keeps a local breadcrumb regardless
    try { localStorage.setItem("vl_crash", error.stack || String(error)) } catch {}
    console.error("Auscula crashed:", error)
  }

  render() {
    if (this.state.error) {
      return (
        <div style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", padding: 24 }}>
          <div className="card" style={{ maxWidth: 460, textAlign: "center" }}>
            <Logo size={40} />
            <h2 className="serif" style={{ margin: "16px 0 8px" }}>Signal lost</h2>
            <p className="muted" style={{ fontSize: "0.95rem" }}>
              Something went wrong on this screen. Your data is safe — reloading usually fixes it.
            </p>
            <div className="row mt-2" style={{ justifyContent: "center" }}>
              <button className="btn primary" onClick={() => window.location.reload()}>Reload Auscula</button>
              <a className="btn outline" href="/">Go home</a>
            </div>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}
