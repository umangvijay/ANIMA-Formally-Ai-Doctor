import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { Logo } from "../components/ui"
import { renderMarkdown } from "../lib/md"

export default function About() {
  const [body, setBody] = useState("## A clearer conversation about your health\nAuscula brings symptom conversations, report explanations, and cited evidence into one workspace. It is designed to help you prepare better questions for a qualified clinician, not replace professional care.")

  useEffect(() => {
    fetch("/api/content/about")
      .then((r) => { if (!r.ok) throw new Error("Content unavailable"); return r.json() })
      .then((d) => d.body_md && setBody(d.body_md))
      .catch(() => {})
  }, [])

  return (
    <>
      <section className="hero" style={{ paddingBottom: 30 }}>
        <div className="wrap" style={{ position: "relative" }}>
          <span className="eyebrow">About</span>
          <h1>Why we built <em className="accent">Auscula</em></h1>
          <div className="split mt-3">
            <div className="md" dangerouslySetInnerHTML={{ __html: renderMarkdown(body, { stripFirstH1: true }) }} />
            <div>
              <div className="card identity-card">
                <Logo size={44} />
                <h3 style={{ color: "var(--ink)" }} className="mt-1">The name</h3>
                <p style={{ color: "var(--ink-soft)", fontSize: "0.95rem" }}>
                  <b>Auscula</b> — from Latin <i>auscultare</i>, "to listen": the root of
                  auscultation, how clinicians hear the body's signals.<br />
                  <b>Vedastra</b> — Sanskrit <i>veda</i> (knowledge) + <i>astra</i> (instrument, star).<br /><br />
                  Not a crystal ball. Not a doctor. An instrument for listening to what your body is saying.
                </p>
              </div>
              <div className="card mt-2">
                <h3>Principles we won't trade</h3>
                <ul style={{ paddingLeft: 20 }} className="muted">
                  <li>Real AI over canned answers</li>
                  <li>Determinism where it matters</li>
                  <li>Graceful degradation over hard failure</li>
                  <li>Safety as a feature</li>
                  <li>Infrastructure you can watch</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </section>
      <section className="section tight center">
        <div className="wrap">
          <h2>Join the people reading their health clearly</h2>
          <div className="row mt-2" style={{ justifyContent: "center" }}>
            <Link to="/signup" className="btn primary large">Get started free</Link>
            <Link to="/contact" className="btn outline large">Talk to the team</Link>
          </div>
        </div>
      </section>
    </>
  )
}
