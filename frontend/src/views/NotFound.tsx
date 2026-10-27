import { Link } from "react-router-dom"
import { Icon } from "../components/ui"

export default function NotFound() {
  return (
    <section className="section center" style={{ minHeight: "70vh", display: "flex", alignItems: "center" }}>
      <div className="wrap">
        <div className="mono-label" style={{ justifyContent: "center", display: "flex", gap: 10 }}>
          <span className="pulse" /> signal lost
        </div>
        <h1 style={{ fontSize: "clamp(3rem, 8vw, 5.5rem)", margin: "12px 0 8px" }}>404</h1>
        <p className="lead" style={{ maxWidth: "44ch", margin: "0 auto" }}>
          This page isn't in the index. The rest of Auscula is — pick a module below.
        </p>
        <div className="row mt-3" style={{ justifyContent: "center" }}>
          <Link to="/" className="btn primary">Home</Link>
          <Link to="/app/chat" className="btn outline">Symptom chat</Link>
          <Link to="/docs" className="btn outline">Docs</Link>
        </div>
        <p className="small mt-3" style={{ display: "flex", gap: 8, justifyContent: "center", alignItems: "center" }}>
          <Icon name="globe" size={13} /> every subsystem is one click away in the dock
        </p>
      </div>
    </section>
  )
}
