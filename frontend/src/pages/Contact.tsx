import { useState } from "react"
import { Icon, Reveal, TiltCard } from "../components/ui"

export default function Contact() {
  const [form, setForm] = useState({ name: "", email: "", subject: "General", message: "" })
  const [state, setState] = useState<"idle" | "busy" | "ok" | "err">("idle")
  const [reply, setReply] = useState("")

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setState("busy")
    try {
      const resp = await fetch("/api/contact", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      })
      const data = await resp.json()
      if (!resp.ok) throw new Error(data?.error?.message || "Failed to send")
      setReply(data.reply || "Message sent.")
      setState("ok")
      setForm({ name: "", email: "", subject: "General", message: "" })
    } catch (err: any) {
      setReply(err?.message || "Failed to send")
      setState("err")
    }
  }

  return (
    <>
      <section className="hero" style={{ paddingBottom: 30 }}>
        <div className="wrap split">
          <Reveal variant="left">
            <div>
              <span className="eyebrow">Contact</span>
              <h1>Talk to a <em className="accent">human</em></h1>
              <p className="lead mt-2" style={{ maxWidth: "46ch" }}>
                Questions, clinic inquiries, press, or a bug you want us to know about — every message is read.
              </p>

              <TiltCard className="card glass" style={{ maxWidth: 420, marginTop: 24 }}>
                <div className="row" style={{ gap: 14 }}>
                  <div className="icon-disc" style={{ margin: 0, width: 52, height: 52 }}><Icon name="users" size={24} /></div>
                  <div>
                    <b style={{ fontSize: "1.05rem" }}>Umang Vijay</b>
                    <div className="small">Founder &amp; Developer, Auscula</div>
                  </div>
                </div>
                <div className="founder-links">
                  <a href="mailto:godumang35@gmail.com">
                    <Icon name="mail" size={16} /> godumang35@gmail.com
                  </a>
                  <a href="https://www.linkedin.com/in/umangvijay/" target="_blank" rel="noopener noreferrer">
                    <Icon name="link" size={16} /> linkedin.com/in/umangvijay
                  </a>
                  <a href="https://github.com/umangvijay" target="_blank" rel="noopener noreferrer">
                    <Icon name="link" size={16} /> github.com/umangvijay
                  </a>
                </div>
              </TiltCard>

              <div className="stack mt-3" style={{ maxWidth: 420, gap: 14 }}>
                <div style={{ display: "grid", gridTemplateColumns: "46px 1fr", gap: 14, alignItems: "start" }}>
                  <div className="icon-disc amber" style={{ margin: 0 }}><Icon name="report" /></div>
                  <div>
                    <b>Clinics &amp; care teams</b>
                    <div className="small">Mention your team size — we'll send the workspace guide</div>
                  </div>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "46px 1fr", gap: 14, alignItems: "start" }}>
                  <div className="icon-disc clay" style={{ margin: 0 }}><Icon name="pulse" /></div>
                  <div>
                    <b>Medical emergencies</b>
                    <div className="small">Auscula is not an emergency service — contact local emergency services</div>
                  </div>
                </div>
              </div>
            </div>
          </Reveal>

          <Reveal variant="right" delay={120}>
            <form className="card" onSubmit={submit}>
              <div className="field">
                <label htmlFor="c-name">Name</label>
                <input id="c-name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </div>
              <div className="field">
                <label htmlFor="c-email">Email</label>
                <input id="c-email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
              </div>
              <div className="field">
                <label htmlFor="c-subject">Subject</label>
                <select id="c-subject" value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })}>
                  <option>General</option>
                  <option>Support</option>
                  <option>Clinics &amp; teams</option>
                  <option>Press</option>
                  <option>Bug report</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="c-msg">Message</label>
                <textarea id="c-msg" required rows={5} value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} />
              </div>
              <button className="btn primary" style={{ width: "100%" }} disabled={state === "busy"}>
                {state === "busy" ? "Sending…" : "Send message"}
              </button>
              {state === "ok" && <p className="form-ok mt-1">{reply}</p>}
              {state === "err" && <p className="form-error mt-1">{reply}</p>}
              <p className="small mt-2">Your email is stored encrypted (AES-256-GCM) and never shared.</p>
            </form>
          </Reveal>
        </div>
      </section>
    </>
  )
}
