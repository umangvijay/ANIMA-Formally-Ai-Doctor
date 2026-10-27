import { useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import { TriageBadge, Aurora, VitalSkyMap, VitalTrace } from "../components/ui"
import { md } from "../lib/hooks"
import { useLang } from "../lib/i18n"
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

const HUD_MERGED = ["NERVOUS SYSTEM · 3 CORES ACTIVE · 72 BPM", "MOTION ACTIVE · DRAG TO LOOK"]
const HUD_FALLBACK = ["vital sky map · 6 zones · 24 signals", "sweep active · parallax on"]

export default function Home() {
  const webgl = useWebGlOk()
  const reduced = usePrefersReducedMotion()
  const sceneOn = webgl === true && !reduced
  const [hudLeft, hudRight] = sceneOn ? HUD_MERGED : HUD_FALLBACK
  useLang()
  const [organ, setOrgan] = useState<{ name: string; loading: boolean; snippets: any[] } | null>(null)
  const [module, setModule] = useState<string | null>(null)

  // BodyConsole module links open panels via event (the console lives inside the hero)
  useEffect(() => {
    const onOpen = (e: Event) => setModule(String((e as CustomEvent).detail || ""))
    window.addEventListener("vl-open-module", onOpen)
    return () => window.removeEventListener("vl-open-module", onOpen)
  }, [])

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
          <span style={{ flex: 1 }} />
          {sceneOn ? <SweepControl /> : null}
        </div>
        <div className="hero-body top">
          {getUser() ? <BodyConsole name={getUser()?.full_name?.split(" ")[0] || ""} /> : (
            <div className="hero-card glass-hero compact anima-hero console-frame">
              <div className="hc-eyebrow"><span className="pulse" /> Anima · The Life Inside the Machine</div>
              <h1 className="anima-wordmark">Anima.</h1>
              <p className="lead" style={{ fontSize: "1.02rem" }}>
                The intelligence that keeps a living system alive — it heals it, runs it, and helps it grow.
              </p>
              <div className="hc-actions">
                <Link to="/signup" className="btn primary">Enter the body →</Link>
                <button className="btn outline" onClick={() => window.dispatchEvent(new CustomEvent("vl-zoom-module", { detail: "ascula" }))}>
                  Meet Ascula
                </button>
              </div>
              <div className="module-links">
                {["ascula", "reflex", "cortex", "marrow"].map((id) => (
                  <button key={id} className="module-link" onClick={() => {
                    setModule(id)
                    window.dispatchEvent(new CustomEvent("vl-zoom-module", { detail: id }))
                  }}>
                    {id === "ascula" ? "ASCULA · heart" : id === "reflex" ? "REFLEX · brainstem" : id === "cortex" ? "CORTEX · memory" : "MARROW · knowledge"}
                  </button>
                ))}
              </div>
              <div className="hc-caption">one living system · four modules</div>
            </div>
          )}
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

      {module && module !== "fusion" && (
      <ModulePanel module={module} onClose={() => { setModule(null); window.dispatchEvent(new CustomEvent("vl-zoom-module", { detail: "fusion" })) }} />
      )}
    </>
  )
}

/* ---------------- ANIMA module dock + telemetry panels ---------------- */
type ModuleDef = {
  id: string; chip: string; sub: string; eyebrow: string; title: string
  tags: string; para: string; facts: [string, string][]; features: string[]
  footer: string; cta: string; href: string
}
const MODULES: ModuleDef[] = [
  {
    id: "ascula", chip: "ASCULA", sub: "Heart", eyebrow: "ASCULA · THE PHYSICIAN",
    title: "The Doctor Who Lives Inside",
    tags: "LISTEN · DIAGNOSE · EXPLAIN",
    para: "Chat with an AI doctor trained on indexed medical knowledge and live evidence — it remembers your history, reads your reports, and tells you honestly when a human must take over.",
    facts: [["RESTING PULSE", "72 BPM"], ["CONDITIONS", "400+ analyzed"], ["ANSWER LATENCY", "1.2 s"], ["GATE", "HUMAN-approved"]],
    features: ["Symptom analysis", "Lab report reader", "Medicine explainer", "24/7 chat"],
    footer: "UPTIME 99.9% · SOURCES PEER-REVIEWED · PRIVACY LOCAL-FIRST",
    cta: "Open the heart →", href: "/app/chat",
  },
  {
    id: "reflex", chip: "REFLEX", sub: "Brainstem", eyebrow: "REFLEX · THE BRAINSTEM",
    title: "The System That Runs Itself",
    tags: "AUTOMATE · MONITOR · HEAL",
    para: "The autonomous nervous system of the suite: a monitor that heals the index and database every 60 seconds, an evolution loop that sweeps WHO, CDC, PubMed, ClinicalTrials.gov and FDA for new medicine, and nightly regression runs that keep the AI honest.",
    facts: [["HEAL CYCLE", "60 s"], ["EVOLVE", "every 2 h"], ["INDEX", "8,000+ chunks"], ["REPAIRS", "automatic"]],
    features: ["Self-healing index", "Knowledge evolution", "Nightly eval suite", "Backup rotation"],
    footer: "AUTONOMY BY DESIGN · OBSERVABLE IN THE OPEN",
    cta: "See the loops →", href: "/app/status",
  },
  {
    id: "cortex", chip: "CORTEX", sub: "Memory", eyebrow: "CORTEX · THE MEMORY",
    title: "Every Number, Remembered",
    tags: "STORE · TREND · RECALL",
    para: "An encrypted memory for everything you share: lab reports become trends, chats become history, family profiles shape every answer — exportable and deletable at any moment.",
    facts: [["PARAMETERS", "35+ extracted"], ["HISTORY", "trend-aware"], ["ENCRYPTION", "AES-256-GCM"], ["EXPORT", "anytime"]],
    features: ["Report trends", "Family profiles", "Conversation search", "Data export"],
    footer: "YOUR DATA · YOUR KEYS · DELETABLE",
    cta: "Open memory →", href: "/app/reports",
  },
  {
    id: "marrow", chip: "MARROW", sub: "Knowledge", eyebrow: "MARROW · THE KNOWLEDGE",
    title: "Where New Medicine Enters the System",
    tags: "INGEST · EVOLVE · CITE",
    para: "The marrow manufactures knowledge: five live sources — WHO, CDC, PubMed, ClinicalTrials.gov, OpenFDA — swept continuously, novelty-checked, structured into briefs, and cited in every answer.",
    facts: [["LIVE FEEDS", "5 sources"], ["INDEX", "8,000+ chunks"], ["NOVELTY", "auto-detected"], ["CITATIONS", "always attached"]],
    features: ["Emerging topics", "Scout digests", "Cited answers", "Nightly evals"],
    footer: "SOURCES PEER-REVIEWED · UPDATED CONTINUOUSLY",
    cta: "Open marrow →", href: "/blog",
  },
]

function ModulePanel({ module, onClose }: { module: string; onClose: () => void }) {
  const m = MODULES.find((x) => x.id === module)
  if (!m) return null
  return (
    <aside className="module-panel glass-strong console-frame" role="dialog" aria-label={m.eyebrow}>
      <button className="cmd-clear" style={{ position: "absolute", top: 12, right: 12 }} onClick={onClose} aria-label="Close">✕</button>
      <span className="mono-label" style={{ color: "var(--amber-ink)" }}>{m.eyebrow}</span>
      <h2 className="serif" style={{ fontSize: "clamp(1.6rem, 2.6vw, 2.2rem)", margin: "8px 0 4px" }}>{m.title}</h2>
      <div className="mono-label" style={{ marginBottom: 10 }}>{m.tags}</div>
      <p className="muted" style={{ fontSize: "0.93rem" }}>{m.para}</p>
      <div className="facts-grid">
        {m.facts.map(([k, v]) => (
          <div key={k} className="fact"><span className="mono-label">{k}</span><b>{v}</b></div>
        ))}
      </div>
      <div className="mono-label mt-2">MODULE FEATURES</div>
      <div className="row mt-1" style={{ gap: 6 }}>
        {m.features.map((f) => <span key={f} className="chip" style={{ cursor: "default" }}>{f}</span>)}
      </div>
      <div className="small mt-2" style={{ letterSpacing: "0.08em" }}>{m.footer}</div>
      <Link to={m.href} className="btn primary mt-2" style={{ width: "100%" }}>{m.cta}</Link>
    </aside>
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
