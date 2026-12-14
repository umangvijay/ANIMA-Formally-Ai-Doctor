import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { Icon, Reveal, TiltCard } from "../components/ui"

type Feature = { icon: string; title: string; desc: string }

export default function Features() {
  const [features, setFeatures] = useState<Feature[]>([])
  const [fallback] = useState<Feature[]>([
    { icon: "chat", title: "Symptom conversations", desc: "Plain-language causes, watch-fors, safe home care, prevention and doctor-visit triggers." },
    { icon: "report", title: "Any-report analysis", desc: "PDF, DOCX, CSV or photo — blood panels, radiology, pathology, discharge summaries." },
    { icon: "trend", title: "History-aware trends", desc: "Reports read against your previous ones." },
    { icon: "globe", title: "Live evidence, cited", desc: "WHO, CDC, PubMed and OpenFDA retrieved in real time." },
    { icon: "shield", title: "Encryption by default", desc: "AES-256-GCM at rest, JWT auth, audit logs." },
    { icon: "brain", title: "Routing that learns", desc: "Reinforcement-learned provider routing trained on your feedback." },
    { icon: "pulse", title: "Self-evolving knowledge", desc: "Novel topics auto-detected and indexed." },
    { icon: "heart", title: "Self-healing infrastructure", desc: "Index, database and providers monitored and auto-repaired." },
  ])

  useEffect(() => {
    fetch("/api/content/features")
      .then((r) => r.json())
      .then((d) => setFeatures(d.meta || []))
      .catch(() => {})
  }, [])

  const list = features.length ? features : fallback
  const deep: Record<string, string> = {
    chat: "Describe what you feel in your own words. Auscula replies with possible causes ranked by likelihood, symptoms to watch for, home-level care that is commonly accepted as safe, preventive steps, and explicit triggers for when to involve a doctor — each labeled routine, soon, urgent, or emergency.",
    report: "Upload a PDF, Word document, CSV export, plain text, or simply photograph the page. The engine detects the report type, extracts parameters deterministically, and the AI layer interprets findings in context — including radiology phrasing like BI-RADS categories or Fleischner follow-up guidance.",
    trend: "Your reports build a timeline. New results are compared to priors automatically: HbA1c improving across quarters, hemoglobin stable, creatinine creeping up — surfaced as trends worth discussing, not alarmist flags.",
    globe: "Answers cite what they used. WHO Disease Outbreak News, CDC newsroom updates, PubMed literature and OpenFDA drug data are pulled live per question and per knowledge-ingestion cycle, with novelty detection for genuinely new topics.",
    shield: "Report text and chat content are encrypted at rest with AES-256-GCM under per-deployment master keys. Authentication uses short-lived JWT access tokens with single-use rotating refresh tokens. Passwords are bcrypt-hashed. Access events are audit-logged; logs are PHI-redacted.",
    brain: "A contextual bandit — an online reinforcement-learning policy — routes every question to the provider that historically performs best for that kind of request, balancing quality, latency and your feedback. Circuit breakers demote failing providers and re-promote them on recovery.",
    pulse: "New diseases emerge; the knowledge base follows. Every few hours the system ingests live feeds, embeds each item, and compares it against the existing corpus centroid. High-novelty items are flagged as emerging topics and indexed immediately — no redeploy needed.",
    heart: "A monitor thread checks vector-index integrity against its database mirror, probes database writability, watches disk space, and tracks provider circuit breakers. On drift or corruption it rebuilds the index from the mirror automatically and logs every repair to the Status page.",
  }

  return (
    <>
      <section className="hero" style={{ paddingBottom: 30 }}>
        <div className="wrap">
          <Reveal><span className="eyebrow">Features</span></Reveal>
          <Reveal delay={80}><h1>A clearer picture.<br /><em className="accent">One connected workspace.</em></h1></Reveal>
          <p className="lead mt-2" style={{ maxWidth: "58ch" }}>
            Explore the systems working together — from the deterministic extractor to the self-evolving
            knowledge loop. Click any feature to see how it actually works.
          </p>
        </div>
      </section>
      <section className="section tight">
        <div className="wrap grid cols-2">
          {list.map((f, i) => (
            <Reveal key={f.title} delay={(i % 2) * 100}>
              <TiltCard style={{ height: "100%" }}>
              <details className="card hoverable feature-acc" style={{ padding: 0, height: "100%" }}>
                <summary style={{ cursor: "pointer", padding: 26, display: "block" }}>
                  <div className="spread">
                    <div className="row" style={{ gap: 14 }}>
                      <div className="icon-disc" style={{ margin: 0 }}><Icon name={f.icon} /></div>
                      <h3 style={{ margin: 0 }}>{f.title}</h3>
                    </div>
                    <span className="spread" style={{ gap: 12 }}>
                      <span className="serif" style={{ color: "var(--amber-ink)", fontStyle: "italic" }}>{String(i + 1).padStart(2, "0")}</span>
                      <span className="acc-plus serif">+</span>
                    </span>
                  </div>
                  <p className="muted mt-1" style={{ marginBottom: 0, fontSize: "0.95rem" }}>{f.desc}</p>
                </summary>
                <div style={{ padding: "0 26px 24px", borderTop: "1px dashed var(--hairline-strong)" }}>
                  <p className="muted mt-2" style={{ fontSize: "0.93rem" }}>{deep[f.icon] || f.desc}</p>
                </div>
              </details>
              </TiltCard>
            </Reveal>
          ))}
        </div>
      </section>
      <section className="section tight center">
        <div className="wrap">
          <Reveal><h2>See it working on your own data</h2></Reveal>
          <Reveal delay={100}>
            <div className="row mt-2" style={{ justifyContent: "center" }}>
              <Link to="/signup" className="btn primary large">Create free account</Link>
              <Link to="/docs" className="btn outline large">Read the API docs</Link>
            </div>
          </Reveal>
        </div>
      </section>
    </>
  )
}
