import { useEffect, useState } from "react"
import { Reveal } from "../components/ui"

type Faq = { q: string; a: string }

export default function FAQ() {
  const [faqs, setFaqs] = useState<Faq[]>([])
  const [query, setQuery] = useState("")
  const [failed, setFailed] = useState(false)
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState<number | null>(0)

  useEffect(() => {
    fetch("/api/content/faq")
      .then((r) => { if (!r.ok) throw new Error("Unavailable"); return r.json() })
      .then((d) => setFaqs(Array.isArray(d.meta) ? d.meta : []))
      .catch(() => setFailed(true))
      .finally(() => setLoading(false))
  }, [])

  return (
    <>
      <section className="hero" style={{ paddingBottom: 30 }}>
        <div className="wrap">
          <span className="eyebrow">FAQ</span>
          <h1>Asked, <em className="accent">answered honestly</em></h1>
        </div>
      </section>
      <section className="section tight">
        <div className="wrap" style={{ maxWidth: 820 }}>
          <div className="faq-search field"><label htmlFor="faq-search">Find an answer</label><input id="faq-search" type="search" placeholder="Search accounts, reports, privacy…" value={query} onChange={event => setQuery(event.target.value)} /></div>
          {loading && <div className="content-skeleton" role="status" aria-label="Loading questions" />}
          {failed && <div className="status-notice" role="status">Questions are unavailable right now. Please try again later or contact the team.</div>}
          {!loading && !failed && !faqs.some(f => (f.q + f.a).toLowerCase().includes(query.toLowerCase())) && <p className="muted">No matching answers. Try another search or contact the team.</p>}
          {faqs.map((f, i) => (f.q + f.a).toLowerCase().includes(query.toLowerCase()) && (
            <Reveal key={f.q} delay={Math.min(i * 50, 300)}><div key={f.q} className={`faq-item ${open === i ? "open" : ""}`}>
              <button aria-expanded={open === i} aria-controls={`faq-answer-${i}`} onClick={() => setOpen(open === i ? null : i)}>
                {f.q}
                <span className="chev serif" style={{ fontSize: "1.4rem" }}>+</span>
              </button>
              <div id={`faq-answer-${i}`} className="faq-body" aria-hidden={open !== i}><p>{f.a}</p></div>
            </div></Reveal>
          ))}
          <div className="disclaimer-note mt-3">
            Can't find your question? The Contact page reaches a human — typically within two business days.
          </div>
        </div>
      </section>
    </>
  )
}
