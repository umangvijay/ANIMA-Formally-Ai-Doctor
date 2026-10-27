import { useEffect, useState } from "react"
import { Reveal } from "../components/ui"

type Faq = { q: string; a: string }

export default function FAQ() {
  const [faqs, setFaqs] = useState<Faq[]>([])
  const [open, setOpen] = useState<number | null>(0)

  useEffect(() => {
    fetch("/api/content/faq")
      .then((r) => r.json())
      .then((d) => setFaqs(d.meta || []))
      .catch(() => {})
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
          {faqs.map((f, i) => (
            <Reveal key={f.q} delay={Math.min(i * 50, 300)}><div key={f.q} className={`faq-item ${open === i ? "open" : ""}`}>
              <button onClick={() => setOpen(open === i ? null : i)}>
                {f.q}
                <span className="chev serif" style={{ fontSize: "1.4rem" }}>+</span>
              </button>
              <div className="faq-body"><p>{f.a}</p></div>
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
