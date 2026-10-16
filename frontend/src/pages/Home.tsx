import { useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import { CountUp, Icon, Reveal, TiltCard, TriageBadge, Aurora, VitalSkyMap, VitalTrace } from "../components/ui"
import { md } from "../lib/hooks"
import { usePack } from "../three/pack"
import { SceneCanvas, usePrefersReducedMotion, useWebGlOk } from "../three/SceneCanvas"

type DemoResult = {
  answer_md: string
  sections: Record<string, any>
  triage: { urgency: string }
  model: { provider?: string; tier?: number }
  disclaimer: string
}

const HUD: Record<string, [string, string]> = {
  orrery: ["vital orrery · 6 organs · 1 core", "scroll to orbit · parallax on"],
  deepscan: ["scan volume · 42 slices · 900 points", "sweep active · scroll to rotate"],
  garden: ["cellular field · 220 living bodies", "drift active · scroll to rotate"],
}

export default function Home() {
  const pack = usePack()
  const webgl = useWebGlOk()
  const reduced = usePrefersReducedMotion()
  const sceneOn = webgl === true && !reduced
  const [hudLeft, hudRight] = HUD[pack] ?? HUD.orrery
  return (
    <>
      {/* ---------------- control-room hero ---------------- */}
      <section className="hero-console">
        <Aurora />
        {sceneOn ? <SceneCanvas pack={pack} /> : <VitalSkyMap />}
        <div className="skymap-hud" aria-hidden>
          <span className="hud-item"><span className="pulse amber" /> {hudLeft}</span>
          <span className="hud-item">{hudRight}</span>
        </div>
        <div className="chip-row">
          <EngineChip />
          <TierChips />
        </div>
        <div className="hero-body">
          <div className="hero-card">
            <div className="hc-eyebrow"><span className="pulse" /> Auscula Vedastra · hear what your body is saying</div>
            <h1>Your body is talking. <em className="accent">We help you listen.</em></h1>
            <p className="lead" style={{ fontSize: "1.04rem" }}>
              Describe what you feel or upload any health report — blood work, X-ray, CT, pathology.
              Auscula answers with <span className="hl">real AI, never canned</span> — generated from a
              living medical index, WHO/CDC/PubMed/FDA feeds, and your own history.
            </p>
            <div className="hc-actions">
              <Link to="/signup" className="btn primary">Create free account</Link>
              <Link to="/app/reports" className="btn outline">
                <span className="pulse" /> Analyze a report
              </Link>
            </div>
            <div className="hc-caption">
              8 subsystems active · guardrails on · AES-256-GCM
            </div>
          </div>
          <ConsoleRack />
        </div>
        <CmdConsole />
      </section>

      <section className="section tight" style={{ paddingTop: 44 }}>
        <div className="wrap">
          <div className="statband" style={{ marginTop: 0 }}>
            <Reveal className="stat" delay={0}><b><CountUp to={35} suffix="+"/></b><span>lab parameters extracted deterministically</span></Reveal>
            <Reveal className="stat" delay={90}><b><CountUp to={3}/></b><span>tiers of AI — works with zero API keys</span></Reveal>
            <Reveal className="stat" delay={180}><b><CountUp to={4}/></b><span>live feeds · WHO · CDC · PubMed · OpenFDA</span></Reveal>
            <Reveal className="stat" delay={270}><b>24/7</b><span>self-evolving &amp; self-healing loops</span></Reveal>
          </div>
        </div>
      </section>

{/* ---------------- how it works ---------------- */}
      <section className="section alt">
        <div className="wrap">
          <Reveal><span className="eyebrow">How it works</span></Reveal>
          <Reveal delay={80}><h2>Two layers keep each other honest</h2></Reveal>
          <div className="grid cols-2 mt-3">
            <Reveal delay={120}>
              <div className="numline">
                <div className="num">01</div>
                <div>
                  <h3>Deterministic extraction you can verify</h3>
                  <p className="muted">
                    Report values are pulled by rules, not vibes — every parameter lands in a table you can
                    check line-by-line against the original document, with reference-range flags computed locally.
                  </p>
                </div>
              </div>
            </Reveal>
            <Reveal delay={240}>
              <div className="numline">
                <div className="num">02</div>
                <div>
                  <h3>AI reasoning you can question</h3>
                  <p className="muted">
                    The language model only explains what the extraction and the medical index support, cites
                    the evidence it used, and says so plainly when evidence is thin. Guardrails screen every
                    answer before it reaches you.
                  </p>
                </div>
              </div>
            </Reveal>
          </div>
        </div>
      </section>

      {/* ---------------- live evidence ---------------- */}
      <section className="section">
        <div className="wrap split">
          <Reveal variant="left">
            <div>
              <span className="eyebrow">Knowledge that moves</span>
              <h2>Answers grounded in <em className="amber">today's</em> medicine, not last year's</h2>
              <p className="lead mt-2">
                The self-evolving loop watches WHO outbreak notices, CDC updates, recent PubMed literature and
                FDA recalls around the clock. New findings are embedded, novelty-checked and indexed — so a
                question about an outbreak that emerged last week still gets a current, cited answer.
              </p>
              <ul className="muted mt-2" style={{ paddingLeft: 20 }}>
                <li>Novel-topic detection flags genuinely new diseases automatically</li>
                <li>Every chat answer carries clickable citations</li>
                <li>OpenFDA drug labels &amp; adverse-event signals pulled live when meds come up</li>
              </ul>
            </div>
          </Reveal>
          <Reveal variant="right" delay={150}>
            <LiveFeed />
          </Reveal>
        </div>
      </section>

      {/* ---------------- tiers ---------------- */}
      <section className="section alt">
        <div className="wrap">
          <Reveal><span className="eyebrow">Reliability by design</span></Reveal>
          <Reveal delay={80}><h2>Three tiers. Zero hard failures.</h2></Reveal>
          <Reveal delay={140}>
            <p className="lead mt-2" style={{ maxWidth: "62ch" }}>
              A reinforcement-learned router picks the best provider per question — and falls through tiers
              gracefully when keys are missing, quotas run out, or a provider has a bad day.
            </p>
          </Reveal>
          <div className="tierladder mt-3" style={{ maxWidth: 760 }}>
            {[
              ["T1", "Gemini + HuggingFace + OpenFDA + local", "full-depth generative analysis", "best quality", "pine", true],
              ["T2", "HuggingFace + OpenFDA + local", "when Gemini is absent or quota-exhausted", "graceful", "amber", false],
              ["T3", "OpenFDA + local models", "grounded offline synthesis from the knowledge index", "always on", "ghost", false],
            ].map(([num, title, sub, tag, color, active], i) => (
              <Reveal key={num as string} delay={i * 110} variant="left">
                <div className={`tier-row ${active ? "active" : ""}`}>
                  <div className="tnum">{num}</div>
                  <div><b>{title}</b><div className="small">{sub}</div></div>
                  <span className={`badge ${color}`}>{tag}</span>
                </div>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* ---------------- features teaser ---------------- */}
      <section className="section">
        <div className="wrap">
          <div className="spread">
            <Reveal>
              <div>
                <span className="eyebrow">What's inside</span>
                <h2>Built like infrastructure, <em className="accent">feels like a companion</em></h2>
              </div>
            </Reveal>
            <Reveal delay={100}><Link to="/features" className="btn outline">All features →</Link></Reveal>
          </div>
          <div className="grid cols-3 mt-3">
            {[
              ["chat", "Symptom conversations", "Causes, what to watch, safe home care, prevention and clear doctor-visit triggers — in plain language."],
              ["report", "Any-report analysis", "PDF, DOCX, CSV or a phone photo. Blood panels, radiology, pathology, discharge summaries and more."],
              ["trend", "History-aware trends", "New reports are read against your previous ones — improving, stable, or worth discussing."],
              ["shield", "Guardrails on every answer", "An input and output safety layer screens for harmful, dangerous or unreliable content before you see it."],
              ["brain", "Learning from you", "Thumbs up/down feeds a reinforcement-learned routing policy — the system literally trains on feedback."],
              ["heart", "Self-healing systems", "The index, database and providers are monitored and repaired automatically, in the open."],
            ].map(([icon, title, desc], i) => (
              <Reveal key={title} delay={(i % 3) * 110}>
                <TiltCard className="card" style={{ height: "100%" }}>
                  <div className="icon-disc"><Icon name={icon} /></div>
                  <h3>{title}</h3>
                  <p className="muted" style={{ fontSize: "0.95rem" }}>{desc}</p>
                </TiltCard>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* ---------------- CTA ---------------- */}
      <section className="section alt">
        <div className="wrap center">
          <Reveal>
            <h2>See your health clearly.</h2>
            <p className="lead mt-1" style={{ maxWidth: "48ch", margin: "12px auto 0" }}>
              Free forever tier. No card, no lock-in, and your data stays encrypted and deletable.
            </p>
            <div className="row mt-3" style={{ justifyContent: "center" }}>
              <Link to="/signup" className="btn primary large">Create free account</Link>
              <Link to="/pricing" className="btn outline large">Compare plans</Link>
            </div>
          </Reveal>
        </div>
      </section>
    </>
  )
}

/* ConsoleRack — the right side of the hero: one rectangular glass instrument
   stack (observation deck) with live vitals · parsed blood panel · engine
   tiers. Polled from the real API with graceful fallbacks when offline. */
function ConsoleRack() {
  const [tier, setTier] = useState<number | null>(null)
  const [provider, setProvider] = useState<string | null>(null)
  const [online, setOnline] = useState<boolean | null>(null)

  useEffect(() => {
    let dead = false
    const poll = () => {
      fetch("/api/system/status")
        .then((r) => r.json())
        .then((d) => {
          if (dead) return
          setTier(d.tiers?.active_tier ?? null)
          setProvider((d.tiers?.serving_provider || "local").toUpperCase())
          setOnline(true)
        })
        .catch(() => { if (!dead) setOnline(false) })
    }
    poll()
    const t = setInterval(poll, 30000)
    return () => { dead = true; clearInterval(t) }
  }, [])

  return (
    <div className="rack" aria-hidden>
      <div className="rack-head">
        <span className={`pulse ${online === false ? "down" : ""}`} />
        observation deck
        <span className="rack-tag">{online === false ? "link standby" : "streaming"}</span>
      </div>
      <div className="rack-body">
        <section className="rack-module">
          <div className="cc-head"><span className="pulse" /> live vitals <span className="cc-tag">72 bpm</span></div>
          <svg className="cc-ecg" viewBox="0 0 220 60" fill="none">
            <polyline
              points="0,34 46,34 62,34 74,10 94,54 108,34 148,34 162,20 176,34 220,34"
              stroke="#C77E32" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round"
            >
              <animate attributeName="stroke-dasharray" values="0 400; 240 400; 400 0" dur="3.6s" repeatCount="indefinite" />
            </polyline>
          </svg>
          <div className="cc-stats">
            <span>SPO₂ <b>98%</b></span>
            <span>RESP <b>14</b></span>
            <span>HRV <b>62</b></span>
          </div>
        </section>

        <section className="rack-module">
          <div className="cc-head">blood panel · parsed</div>
          <div className="cc-row"><span>Hemoglobin</span><b>10.5</b><i className="cp low">low</i></div>
          <div className="cc-row"><span>Glucose fasting</span><b>118</b><i className="cp high">high</i></div>
          <div className="cc-row"><span>TSH</span><b>2.1</b><i className="cp ok">normal</i></div>
        </section>

        <section className="rack-module">
          <div className="cc-head">engine tiers</div>
          {[1, 2, 3].map((n) => (
            <div key={n} className={`tier-line ${tier === n ? "on" : ""}`}>
              <span className="tl-num">T{n}</span>
              <span className="tl-bar"><i style={{ width: n === 1 ? "92%" : n === 2 ? "70%" : "45%" }} /></span>
            </div>
          ))}
        </section>
      </div>
      <div className="rack-foot">
        <span>engine: {provider || "…"}</span>
        <span>tier: {tier ?? "—"}</span>
        <span>link: {online === false ? "down" : online ? "ok" : "…"}</span>
      </div>
    </div>
  )
}

function EngineChip() {
  const [chunks, setChunks] = useState<number | null>(null)
  const [provider, setProvider] = useState<string>("")
  const [keys, setKeys] = useState<number | null>(null)
  const [online, setOnline] = useState<boolean | null>(null)
  useEffect(() => {
    fetch("/api/health").then((r) => r.json()).then((d) => setChunks(d.index_chunks)).catch(() => setOnline(false))
    const poll = () =>
      fetch("/api/system/status")
        .then((r) => r.json())
        .then((d) => {
          setOnline(true)
          setProvider((d.tiers?.serving_provider || "local").toUpperCase())
          const gp = (d.tiers?.providers || []).find((p: any) => p.provider === "gemini")
          if (gp?.pool) setKeys(gp.pool.healthy)
        })
        .catch(() => setOnline(false))
    poll()
    const t = setInterval(poll, 30000)
    return () => clearInterval(t)
  }, [])
  return (
    <span className="engine-chip">
      <span className={`pulse ${online === false ? "down" : ""}`} />{" "}
      {online === false ? (
        <>engine: standby · link down · retrying</>
      ) : (
        <>
          engine: {provider || "…"} · {chunks ? `${chunks.toLocaleString()} chunks` : "warming up"}
          {keys !== null && keys > 0 ? ` · ${keys} api key${keys > 1 ? "s" : ""} pooled` : ""} · guardrails on
        </>
      )}
    </span>
  )
}

function TierChips() {
  const [tier, setTier] = useState<number | null>(null)
  useEffect(() => {
    const poll = () =>
      fetch("/api/system/status").then((r) => r.json()).then((d) => setTier(d.tiers?.active_tier ?? null)).catch(() => {})
    poll()
    const t = setInterval(poll, 30000) // keep the active tier live
    return () => clearInterval(t)
  }, [])
  const defs: Record<number, string> = {
    1: "Tier 1 · Gemini + HuggingFace + OpenFDA + local",
    2: "Tier 2 · HuggingFace + OpenFDA + local",
    3: "Tier 3 · OpenFDA + local (no cloud keys configured)",
  }
  return (
    <span className="tier-chips" title={tier ? `Active: ${defs[tier]} — click to open the live tier monitor` : "checking active tier…"}>
      <Link to="/app/status" style={{ color: "inherit", textDecoration: "none" }}>tier</Link>
      {[1, 2, 3].map((n) => (
        <Link key={n} to="/app/status" className={tier === n ? "live" : ""} style={{ color: tier === n ? "inherit" : undefined, textDecoration: "none" }} title={defs[n]}>
          {`T${n}`}
        </Link>
      ))}
    </span>
  )
}

function CmdConsole() {
  const [message, setMessage] = useState("")
  const [busy, setBusy] = useState(false)
  const [answer, setAnswer] = useState("")
  const [result, setResult] = useState<DemoResult | null>(null)
  const [error, setError] = useState("")
  const resultsRef = useRef<HTMLDivElement>(null)

  async function run(q?: string) {
    const text = (q ?? message).trim()
    if (text.length < 8 || busy) return
    setBusy(true); setError(""); setAnswer(""); setResult(null)
    try {
      const resp = await fetch("/api/demo/analyze", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
      })
      if (!resp.ok) {
        const body = await resp.json().catch(() => null)
        throw new Error(body?.error?.message || `Engine returned ${resp.status}`)
      }
      const data: DemoResult = await resp.json()
      const full = data.answer_md
      for (let i = 0; i < full.length; i += 8) {
        setAnswer(full.slice(0, i))
        await new Promise((r) => setTimeout(r, 6))
      }
      setAnswer(full)
      setResult(data)
      requestAnimationFrame(() => resultsRef.current?.scrollTo({ top: resultsRef.current.scrollHeight }))
    } catch (e: any) {
      setError(e?.message || "Engine unreachable")
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="cmd">
      {(busy || answer || error) && (
        <div className="cmd-results" ref={resultsRef} style={{ position: "relative" }}>
          <button
            className="cmd-clear"
            onClick={() => { setAnswer(""); setResult(null); setError("") }}
          >
            clear ✕
          </button>
          {busy && <div className="stage" style={{ padding: "4px 0 10px" }}><VitalTrace /> generating from live evidence…</div>}
          {error && <p className="form-error">{error}</p>}
          {answer && <div className="md" style={{ fontSize: "0.9rem" }} dangerouslySetInnerHTML={{ __html: md(answer) }} />}
          {result && (
            <div className="row mt-1" style={{ gap: 8 }}>
              <TriageBadge urgency={result.triage?.urgency || "routine"} />
              {result.model?.tier !== undefined && <span className="badge ghost">tier {result.model.tier}</span>}
              <span className="small">demo not saved — sign in to keep history</span>
            </div>
          )}
        </div>
      )}
      <form
        className="cmd-form"
        onSubmit={(e) => { e.preventDefault(); run() }}
      >
        <span className="prompt-char">▸</span>
        <input
          placeholder="describe a symptom — the engine answers with cited evidence…"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
        />
        <button className="btn primary" disabled={busy || message.trim().length < 8}>
          {busy ? "…" : "Run ▸"}
        </button>
      </form>
      <div className="cmd-meta">
        <div className="cmd-chips">
          {["dry cough and fever for 4 days", "HbA1c 6.8 — what does it mean", "tired and dizzy when standing"].map((q) => (
            <button key={q} className="chip" onClick={() => { setMessage(q); run(q) }} disabled={busy}>{q}</button>
          ))}
        </div>
        <span className="mono-label">real engine · no account</span>
      </div>
    </div>
  )
}

function LiveFeed() {
  const [items, setItems] = useState<{ title: string; url: string; source: string }[]>([])
  const [live, setLive] = useState<boolean | null>(null)

  useEffect(() => {
    fetch("/api/knowledge/emerging")
      .then((r) => r.json())
      .then((d) => {
        if (d.topics?.length) {
          setItems(d.topics.slice(0, 6))
          setLive(true)
        } else {
          setLive(false)
        }
      })
      .catch(() => setLive(false))
  }, [])

  return (
    <div className="feedstrip">
      <header>
        <span>Live from WHO · CDC · PubMed · FDA</span>
        {live === true && <span className="badge sage"><span className="pulse" /> streaming</span>}
        {live === false && <span className="badge amber">warming up</span>}
      </header>
      {items.length === 0 ? (
        <div style={{ padding: 20 }} className="small">
          The self-evolving loop ingests WHO Disease Outbreak News, CDC updates, PubMed and OpenFDA
          recalls every few hours. Novel items appear here — {live === false ? "the first sweep is still running." : "nothing novel flagged yet."}
        </div>
      ) : (
        <ul>
          {items.map((it) => (
            <li key={it.url}>
              <a href={it.url} target="_blank" rel="noopener noreferrer">
                <span className={`src ${it.source}`}>{it.source}</span>
                {it.title}
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
