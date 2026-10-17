import { useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import { CountUp, Icon, Reveal, TiltCard, TriageBadge, Aurora, VitalSkyMap, VitalTrace } from "../components/ui"
import { md } from "../lib/hooks"
import { t, useLang } from "../lib/i18n"
import { SceneCanvas, sweepStore, usePrefersReducedMotion, useWebGlOk, type SweepSpeed } from "../three/SceneCanvas"
import { getUser } from "../lib/api"
import { BodyConsole } from "../components/BodyConsole"

type DemoResult = {
  answer_md: string
  sections: Record<string, any>
  triage: { urgency: string }
  model: { provider?: string; tier?: number }
  disclaimer: string
}

const HUD_MERGED = ["scan volume · 42 slices · 900 points", "sweep active · drag to rotate"]
const HUD_FALLBACK = ["vital sky map · 6 zones · 24 signals", "sweep active · parallax on"]

export default function Home() {
  const webgl = useWebGlOk()
  const reduced = usePrefersReducedMotion()
  const sceneOn = webgl === true && !reduced
  const [hudLeft, hudRight] = sceneOn ? HUD_MERGED : HUD_FALLBACK
  useLang()
  const [organ, setOrgan] = useState<{ name: string; loading: boolean; snippets: any[] } | null>(null)

  useEffect(() => {
    let dead = false
    let last = 0
    const onOrgan = (e: Event) => {
      const name = String((e as CustomEvent).detail || "")
      if (Date.now() - last < 700) return
      last = Date.now()
      setOrgan({ name, loading: true, snippets: [] })
      const QUERY: Record<string, string> = {
        HEART: "cardiac chest pain blood pressure",
        LUNGS: "asthma breathing respiration",
        LIVER: "liver function jaundice",
        BRAIN: "headache migraine neurological",
        NUTRITION: "nutrition diet vitamins",
        SLEEP: "sleep hygiene insomnia",
        HYDRATION: "dehydration oral rehydration",
      }
      fetch(`/api/knowledge/lookup?q=${encodeURIComponent(QUERY[name] || name)}`)
        .then((r) => r.json())
        .then((d) => { if (!dead) setOrgan({ name, loading: false, snippets: d.snippets || [] }) })
        .catch(() => { if (!dead) setOrgan({ name, loading: false, snippets: [] }) })
    }
    window.addEventListener("vl-organ", onOrgan)
    return () => { dead = true; window.removeEventListener("vl-organ", onOrgan) }
  }, [])
  return (
    <>
      {/* ---------------- control-room hero ---------------- */}
      <section className="hero-console">
        <Aurora />
        {sceneOn ? <SceneCanvas /> : <VitalSkyMap />}
        <div className="skymap-hud" aria-hidden>
          <span className="hud-item"><span className="pulse amber" /> {hudLeft}</span>
          <span className="hud-item" id="hud-slice">{hudRight}</span>
        </div>
        <div className="chip-row">
          {sceneOn ? <SweepControl /> : null}
          <EngineChip />
        </div>
        <AtlasRail />
        <div className="hero-body top">
          {getUser() ? <BodyConsole name={getUser()?.full_name?.split(" ")[0] || ""} /> : <div className="hero-card glass-hero compact">
            <div className="hc-eyebrow"><span className="pulse" /> {t("hero.eyebrow")}</div>
            <h1>{t("hero.h1a")} <em className="accent">{t("hero.h1b")}</em></h1>
            <p className="lead" style={{ fontSize: "1rem" }}>{t("hero.lead")}</p>
            <div className="hc-actions">
              <Link to="/signup" className="btn primary">{t("hero.cta1")}</Link>
              <Link to="/app/reports" className="btn outline">
                <span className="pulse" /> {t("hero.cta2")}
              </Link>
            </div>
            <div className="hc-caption">
              8 subsystems active · guardrails on · AES-256-GCM · drag the scan · click the amber flag
            </div>
          </div>}
        </div>
        <div className="scroll-hint" aria-hidden>
          <span>scroll</span>
          <i />
        </div>
        {organ && (
          <div className="organ-card glass-strong" role="dialog" aria-label={`${organ.name} knowledge`}>
            <div className="spread">
              <span className="mono-label" style={{ color: "var(--amber-ink)" }}>INDEX · {organ.name}</span>
              <button className="cmd-clear" style={{ position: "static" }} onClick={() => setOrgan(null)}>close ✕</button>
            </div>
            {organ.loading && <div className="small" style={{ padding: "8px 0" }}>Searching the medical index…</div>}
            {!organ.loading && organ.snippets.length === 0 && (
              <div className="small" style={{ padding: "8px 0" }}>No indexed snippet for this region yet.</div>
            )}
            {organ.snippets.map((s: any, i: number) => (
              <div key={i} className="evidence-item">
                <a href={s.url || undefined} target="_blank" rel="noopener noreferrer">
                  {s.title || s.source}
                </a>
                <div className="meta">{String(s.summary || "").slice(0, 180)}…</div>
              </div>
            ))}
            <div className="small" style={{ marginTop: 8, borderTop: "1px dashed var(--hairline)", paddingTop: 8 }}>
              Live from the Auscula knowledge index — ask a full question in the console below.
            </div>
          </div>
        )}
        <CmdConsole />
      </section>

      <section className="section tight" style={{ paddingTop: 44 }} data-sec="THE ENGINE">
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
      <section className="section alt" data-sec="HOW IT WORKS">
        <div className="wrap">
          <Reveal><span className="eyebrow">How it works</span></Reveal>
          <Reveal delay={80} variant="blur"><h2>Two layers keep each other honest</h2></Reveal>
          <div className="grid cols-2 mt-3">
            <Reveal delay={120} variant="blur">
              <TiltCard className="glass-up card hoverable" style={{ height: "100%" }}>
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
              </TiltCard>
            </Reveal>
            <Reveal delay={240} variant="blur">
              <TiltCard className="glass-up card hoverable" style={{ height: "100%" }}>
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
              </TiltCard>
            </Reveal>
          </div>
        </div>
      </section>

      {/* ---------------- live evidence ---------------- */}
      <section className="section" data-sec="LIVE EVIDENCE">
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

      {/* ---------------- features teaser ---------------- */}
      <section className="section alt" data-sec="WHAT'S INSIDE">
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
              <Reveal key={title} delay={(i % 3) * 110} variant="blur">
                <TiltCard className="glass-up card hoverable" style={{ height: "100%" }}>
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
      <section className="section" data-sec="BEGIN">
        <div className="wrap">
          <Reveal variant="blur">
            <div className="glass-hero cta-hero">
              <h2>See your health clearly.</h2>
              <p className="lead mt-1" style={{ maxWidth: "48ch", margin: "12px auto 0" }}>
                Free forever tier. No card, no lock-in, and your data stays encrypted and deletable.
              </p>
              <div className="row mt-3" style={{ justifyContent: "center" }}>
                <Link to="/signup" className="btn primary large">Create free account</Link>
                <Link to="/pricing" className="btn outline large">Compare plans</Link>
              </div>
            </div>
          </Reveal>
        </div>
      </section>

      <SectionHud />
    </>
  )
}

const ATLAS: { label: string; organ: string; query: string }[] = [
  { label: "CARDIAC", organ: "HEART", query: "cardiac chest pain blood pressure" },
  { label: "NEURAL", organ: "BRAIN", query: "headache migraine neurological" },
  { label: "METABOLIC", organ: "LIVER", query: "hba1c glucose diabetes thyroid" },
  { label: "PULMONARY", organ: "LUNGS", query: "asthma breathing respiration" },
]

/* AtlasRail — the body-system navigator: flies the camera to the organ and
   opens its real indexed knowledge card. V1 of the Anatomical Atlas. */
function AtlasRail() {
  return (
    <div className="atlas-rail" role="navigation" aria-label="Body systems">
      <span className="rail-label">atlas ·</span>
      {ATLAS.map((a) => (
        <button key={a.label} onClick={() => {
          window.dispatchEvent(new CustomEvent("vl-focus-organ", { detail: a.organ }))
          setTimeout(() => window.dispatchEvent(new CustomEvent("vl-organ", { detail: a.organ })), 500)
        }}>
          {a.label}
        </button>
      ))}
    </div>
  )
}

/* SweepControl — Astraea-style speed chips for the scan ring (Deep Scan only). */
function SweepControl() {
  const [speed, setSpeed] = useState<SweepSpeed>(sweepStore.get())
  useEffect(() => {
    const unsub = sweepStore.subscribe(() => setSpeed(sweepStore.get()))
    return () => { unsub() }
  }, [])
  return (
    <span className="speed-chips" role="group" aria-label="Scan sweep speed">
      <span className="sc-label">SWEEP</span>
      {([0.5, 1, 2] as SweepSpeed[]).map((v) => (
        <button key={v} className={speed === v ? "on" : ""} onClick={() => sweepStore.set(v)} aria-pressed={speed === v}>
          {v}×
        </button>
      ))}
    </span>
  )
}

/* SectionHud — a tiny fixed HUD that names the section you're in,
   Astraea-style console microcopy. */
function SectionHud() {
  const [label, setLabel] = useState("01 · THE ENGINE")
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const sections = Array.from(document.querySelectorAll<HTMLElement>("[data-sec]"))
    const names = sections.map((s) => s.dataset.sec || "")
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) {
            const i = sections.indexOf(e.target as HTMLElement)
            if (i >= 0) setLabel(`${String(i + 1).padStart(2, "0")} · ${names[i]}`)
          }
        }
      },
      { rootMargin: "-45% 0px -45% 0px" },
    )
    sections.forEach((s) => io.observe(s))
    return () => io.disconnect()
  }, [])
  return (
    <div className="sec-hud" ref={ref} aria-hidden>{label}</div>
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
