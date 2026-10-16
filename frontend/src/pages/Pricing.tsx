import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { Reveal, TiltCard } from "../components/ui"

type Plan = { plan: string; price: number; period: string; tagline: string; features: string[]; cta: string; highlight: boolean }
type Currency = "USD" | "INR"

const USD = (n: number) => (n === 0 ? "Free" : `$${n.toLocaleString("en-US")}`)
const inrOf = (usd: number) => Math.max(49, Math.round((usd * 83.7) / 50) * 50 - 1)
const INR = (n: number) => `₹${n.toLocaleString("en-IN")}`

export default function Pricing() {
  const [plans, setPlans] = useState<Plan[]>([])
  const [annual, setAnnual] = useState(false)
  const [currency, setCurrency] = useState<Currency>("USD")

  useEffect(() => {
    fetch("/api/content/pricing")
      .then((r) => r.json())
      .then((d) => setPlans(d.meta || []))
      .catch(() => {})
  }, [])

  function priceOf(p: Plan): string {
    if (p.price === 0) return "Free"
    const monthly = currency === "USD" ? p.price : inrOf(p.price)
    const shown = annual ? monthly * 10 : monthly
    return currency === "USD" ? USD(shown) : INR(shown)
  }
  function periodOf(p: Plan): string {
    if (p.price === 0) return p.period
    return annual ? "/ year" : `/${p.period.replace("per ", "")}`
  }
  /* the other currency, always visible alongside the toggle */
  function altOf(p: Plan): string {
    if (p.price === 0) return ""
    const monthly = currency === "USD" ? inrOf(p.price) : p.price
    const shown = annual ? monthly * 10 : monthly
    return `≈ ${currency === "USD" ? INR(shown) : USD(shown)}${annual ? " / yr" : ""}`
  }

  return (
    <>
      <section className="hero" style={{ paddingBottom: 20 }}>
        <div className="wrap center">
          <Reveal><span className="eyebrow" style={{ justifyContent: "center" }}>Pricing</span></Reveal>
          <Reveal delay={80}><h1 style={{ maxWidth: "none" }}>Simple plans, <em className="accent">honest math</em></h1></Reveal>
          <Reveal delay={140}>
            <p className="lead mt-2" style={{ maxWidth: "50ch", margin: "14px auto 0" }}>
              Start free forever. Upgrade when Auscula becomes part of your routine.
            </p>
          </Reveal>
          <Reveal delay={200}>
            <div className="row mt-3" style={{ justifyContent: "center", gap: 14 }}>
              <div className="seg" role="group" aria-label="Billing period">
                <button className={!annual ? "on" : ""} onClick={() => setAnnual(false)} aria-pressed={!annual}>Monthly</button>
                <button className={annual ? "on" : ""} onClick={() => setAnnual(true)} aria-pressed={annual}>Annual · 2 months free</button>
              </div>
              <div className="seg" role="group" aria-label="Currency">
                <button className={currency === "USD" ? "on" : ""} onClick={() => setCurrency("USD")} aria-pressed={currency === "USD"}>$ USD</button>
                <button className={currency === "INR" ? "on" : ""} onClick={() => setCurrency("INR")} aria-pressed={currency === "INR"}>₹ INR</button>
              </div>
            </div>
          </Reveal>
        </div>
      </section>

      <section className="section tight">
        <div className="wrap grid cols-3" style={{ alignItems: "stretch", paddingTop: 14 }}>
          {plans.map((p, i) => (
            <Reveal key={p.plan} delay={i * 120} variant="zoom" style={{ display: "contents" }}>
              <TiltCard style={{ display: "flex", borderRadius: 20 }}>
                <div className={`card price-card hoverable glass-strong ${p.highlight ? "highlight" : ""}`} style={{ width: "100%" }}>
                  {p.highlight && <span className="tag">Most popular</span>}
                  <div className="mono-label" style={{ color: "var(--amber-ink)" }}>plan · {String(i + 1).padStart(2, "0")}</div>
                  <h3 style={{ marginBottom: 2 }}>{p.plan}</h3>
                  <div className="small">{p.tagline}</div>
                  <div className="price">
                    {priceOf(p)}
                    <small> {periodOf(p)}</small>
                  </div>
                  <div className="price-alt">{altOf(p)}</div>
                  <ul>
                    {p.features.map((f) => <li key={f}>{f}</li>)}
                  </ul>
                  <Link to={p.price === 0 ? "/signup" : p.plan === "Clinic" ? "/contact" : "/signup"} className={`btn ${p.highlight ? "primary" : "outline"}`} style={{ width: "100%" }}>
                    {p.cta}
                  </Link>
                </div>
              </TiltCard>
            </Reveal>
          ))}
        </div>
        {plans.length === 0 && (
          <div className="wrap center muted">Loading plans from the content API…</div>
        )}
      </section>

      <section className="section tight">
        <div className="wrap">
          <hr className="dotrule" />
          <div className="grid cols-3">
            {[
              ["What counts as a report analysis?", "One uploaded document — PDF, image, DOCX — analyzed once, including parameter extraction, trend comparison against your history, and the AI interpretation. Re-reading an analysis you already have is free."],
              ["Do I need my own API keys?", "No. Auscula runs its tier system for you. Clinic (teams) can bring their own Gemini / HuggingFace keys to route through their own accounts."],
              ["What happens to my data if I downgrade?", "Nothing is deleted. Reports and chats remain encrypted and accessible read-only; you can export or permanently delete everything at any time from Settings."],
            ].map(([q, a], i) => (
              <Reveal key={q} delay={i * 100}>
                <h3>{q}</h3>
                <p className="muted small">{a}</p>
              </Reveal>
            ))}
          </div>
        </div>
      </section>
    </>
  )
}
