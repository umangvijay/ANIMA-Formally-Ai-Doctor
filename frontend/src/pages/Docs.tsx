import { useEffect, useState } from "react"
import { Reveal } from "../components/ui"
import { renderMarkdown } from "../lib/md"

/* SVG diagrams — architecture + data flow (theme-aware via CSS classes) */
function ArchitectureDiagram() {
  return (
    <div className="diagram">
      <svg viewBox="0 0 920 420" role="img" aria-label="Auscula architecture diagram">
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#C77E32" />
          </marker>
          <marker id="arrow-faint" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#8a968f" />
          </marker>
        </defs>
        <text className="dlabel" x="20" y="26">Client</text>
        <rect className="dnode-hl" x="20" y="38" width="200" height="64" rx="12" />
        <text className="dtext" x="120" y="66" textAnchor="middle">React 19 + Vite (TS)</text>
        <text className="dtext-sub" x="120" y="84" textAnchor="middle">public site + app · SSE chat</text>

        <text className="dlabel" x="360" y="26">API — FastAPI</text>
        <rect className="dnode-hl" x="360" y="38" width="200" height="64" rx="12" />
        <text className="dtext" x="460" y="66" textAnchor="middle">REST + SSE · JWT auth</text>
        <text className="dtext-sub" x="460" y="84" textAnchor="middle">rate limiting · guardrails</text>

        <text className="dlabel" x="640" y="26">Intelligence</text>
        <rect className="dnode" x="620" y="38" width="140" height="44" rx="12" />
        <text className="dtext" x="690" y="65" textAnchor="middle">TierRouter</text>
        <rect className="dnode" x="780" y="38" width="120" height="44" rx="12" />
        <text className="dtext" x="840" y="65" textAnchor="middle">LinUCB bandit</text>

        {/* tier boxes */}
        <rect className="dnode" x="620" y="110" width="280" height="120" rx="14" />
        <text className="dtext" x="760" y="134" textAnchor="middle">Tier 1 · Gemini</text>
        <text className="dtext" x="760" y="162" textAnchor="middle">Tier 2 · HuggingFace</text>
        <text className="dtext" x="760" y="190" textAnchor="middle">Tier 3 · local models</text>
        <text className="dtext-sub" x="760" y="214" textAnchor="middle">circuit breakers · graceful fallthrough</text>

        {/* knowledge row */}
        <rect className="dnode" x="20" y="180" width="200" height="64" rx="12" />
        <text className="dtext" x="120" y="208" textAnchor="middle">RAG pipeline</text>
        <text className="dtext-sub" x="120" y="226" textAnchor="middle">chunk → embed → retrieve</text>
        <rect className="dnode" x="20" y="280" width="200" height="64" rx="12" />
        <text className="dtext" x="120" y="308" textAnchor="middle">ChromaDB vectors</text>
        <text className="dtext-sub" x="120" y="326" textAnchor="middle">+ SQLite mirror</text>

        <rect className="dnode" x="360" y="180" width="200" height="64" rx="12" />
        <text className="dtext" x="460" y="208" textAnchor="middle">Medical engines</text>
        <text className="dtext-sub" x="460" y="226" textAnchor="middle">symptoms · reports · vision</text>

        <rect className="dnode" x="620" y="280" width="280" height="110" rx="14" />
        <text className="dtext" x="760" y="304" textAnchor="middle">Live evidence</text>
        <text className="dtext-sub" x="760" y="326" textAnchor="middle">WHO · CDC · PubMed · OpenFDA</text>
        <text className="dtext-sub" x="760" y="344" textAnchor="middle">self-evolving loop (2h)</text>
        <text className="dtext-sub" x="760" y="362" textAnchor="middle">novelty detection → emerging topics</text>

        <rect className="dnode" x="360" y="280" width="200" height="64" rx="12" />
        <text className="dtext" x="460" y="308" textAnchor="middle">Learning loops</text>
        <text className="dtext-sub" x="460" y="326" textAnchor="middle">RLHF feedback · self-heal</text>

        {/* flows */}
        <path className="dflow" d="M220 70 L 356 70" />
        <path className="dflow" d="M560 70 L 616 70" />
        <path className="dflow" d="M760 82 L 760 106" />
        <path className="dflow-back" d="M460 102 L 460 176" />
        <path className="dflow" d="M224 212 L 356 212" />
        <path className="dflow-back" d="M120 276 L 120 248" />
        <path className="dflow" d="M620 312 L 564 312" />
        <path className="dflow-back" d="M560 300 C 590 300, 640 250, 760 244" />
        <text className="dtext-sub" x="240" y="62">HTTPS / JSON · SSE</text>
        <text className="dtext-sub" x="255" y="204">retrieve top-k + MMR</text>
        <text className="dtext-sub" x="600" y="298">citations</text>
      </svg>
    </div>
  )
}

function DataFlowDiagram() {
  return (
    <div className="diagram">
      <svg viewBox="0 0 920 260" role="img" aria-label="Chat request data flow diagram">
        <defs>
          <marker id="arrow2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#C77E32" />
          </marker>
        </defs>
        <text className="dlabel" x="20" y="26">What happens when you send a message</text>
        {[
          ["1", "Safety &\nguardrails", 20],
          ["2", "Retrieve\n(knowledge +\nyour reports)", 170],
          ["3", "Live evidence\n(WHO · FDA ·\nPubMed)", 320],
          ["4", "Bandit picks\nthe provider", 470],
          ["5", "LLM generates\n(JSON schema)", 620],
          ["6", "Output guard\n+ citations", 780],
        ].map(([n, label, x]) => (
          <g key={n as string}>
            <rect className="dnode-hl" x={x as number} y="44" width="120" height="92" rx="14" />
            <circle cx={(x as number) + 20} cy="66" r="11" fill="#14584A" />
            <text x={(x as number) + 20} y="70" textAnchor="middle" fill="#f6f1e7" fontSize="11" fontWeight="700">{n}</text>
            {(label as string).split("\n").map((l, li) => (
              <text key={li} className="dtext" x={(x as number) + 60} y={92 + li * 15} textAnchor="middle">{l}</text>
            ))}
          </g>
        ))}
        <path className="dflow" d="M140 90 L 166 90" markerEnd="url(#arrow2)" />
        <path className="dflow" d="M290 90 L 316 90" markerEnd="url(#arrow2)" />
        <path className="dflow" d="M440 90 L 466 90" markerEnd="url(#arrow2)" />
        <path className="dflow" d="M590 90 L 616 90" markerEnd="url(#arrow2)" />
        <path className="dflow" d="M740 90 L 776 90" markerEnd="url(#arrow2)" />
        <rect className="dnode" x="780" y="170" width="120" height="58" rx="14" />
        <text className="dtext" x="840" y="194" textAnchor="middle">Structured answer</text>
        <text className="dtext-sub" x="840" y="212" textAnchor="middle">saved encrypted</text>
        <path className="dflow" d="M840 136 L 840 166" markerEnd="url(#arrow2)" />
        <text className="dtext-sub" x="20" y="180">Emergency or crisis phrases skip steps 2–5 entirely —</text>
        <text className="dtext-sub" x="20" y="198">a fixed safety protocol answers immediately.</text>
      </svg>
    </div>
  )
}

const FEATURES_DEEP = [
  {
    name: "Symptom conversations",
    plain: "Type what you feel in normal words — \"tired and dizzy when I stand up\". Auscula answers with: the likely causes (each with its proper medical name and everyday name), what the condition actually is, symptoms to watch for, home care that's genuinely safe (herbal remedies include their botanical names), prevention, and the exact moments when a doctor should be involved — labelled routine, soon, urgent or emergency.",
    behind: "Retrieval from the medical index + your history + live WHO/CDC/PubMed/OpenFDA evidence → LLM synthesis against a strict JSON schema → guardrails scan → structured UI.",
  },
  {
    name: "Any-report analysis",
    plain: "Upload blood work, X-rays, CT/MRI reports, biopsy/pathology notes, discharge summaries or prescriptions — as PDF, Word, CSV, text or a phone photo. You get the extracted values as a checkable table (with the reference ranges printed on your own report), plain-language explanation of anything abnormal, trends against your previous uploads, and questions worth asking your doctor.",
    behind: "Text extraction (pdfplumber/PyPDF2/docx) or vision analysis → report-type detection → deterministic 35+-parameter extractor → trend join with your history → retrieval + LLM synthesis → guardrails.",
  },
  {
    name: "The three-tier engine",
    plain: "Tier 1 (Gemini + HuggingFace + OpenFDA + local) gives the deepest answers. If Gemini is missing or out of quota, Tier 2 takes over. With no cloud keys at all, Tier 3 still produces grounded answers from the local knowledge index — shorter, clearly labelled, never fake. You can watch which tier is serving on the Status page.",
    behind: "TierRouter with per-provider circuit breakers, model fallback lists, and a hybrid LinUCB + Thompson-sampling bandit choosing the provider per question.",
  },
  {
    name: "Learning from your feedback",
    plain: "Every answer has 👍 / 👎 buttons. Your rating is a real training signal: it updates the routing policy, temporarily demotes providers that collect dislikes, and builds preference datasets for future fine-tuning.",
    behind: "Reward = user feedback + latency + success. Beta posterior over recency-weighted rewards per arm; cooldown after 3 consecutive dislikes; DPO-pair export endpoint.",
  },
  {
    name: "Self-evolving knowledge",
    plain: "Medicine moves. Every two hours Auscula pulls WHO and CDC feeds, PubMed literature on emerging topics, and FDA recalls, embeds them, and compares each against everything already indexed. Something genuinely new (a new outbreak, a renamed variant) gets flagged as an emerging topic and enters the index — so answers stay current without shipping new code.",
    behind: "Embedding-centroid novelty detection; duplicates fall; novel items ingest with source URLs; EmergingTopic feed powers the homepage strip.",
  },
  {
    name: "Self-healing infrastructure",
    plain: "The system watches itself: vector-index integrity vs its database mirror, database writability, disk space, provider health. If the index drifts or corrupts, it rebuilds itself from the mirror and logs exactly what it did — visible on the Status page, always.",
    behind: "Monitor thread every 60s; repairs are idempotent and audited in the health_events table; empty chat threads pruned automatically.",
  },
  {
    name: "Guardrails",
    plain: "Two safety screens. Before the AI: requests for dangerous things (overdose amounts, making poisons, faking prescriptions) are refused kindly, and prompt-injection attempts are defused. After the AI: generated text is scanned — prescription dosing instructions, harm how-tos, unverifiable statistics and fabricated citations are removed and replaced with safe framing. Emergency phrases (chest pain, stroke signs, suicidal thoughts) bypass the AI entirely and get immediate crisis protocol answers with real helpline numbers.",
    behind: "guard_input() pre-check → wrapped message (injection-safe) → guard_output() redaction pass with per-intervention flags in the response meta.",
  },
  {
    name: "Security & privacy",
    plain: "Your report text and chats are encrypted at rest with AES-256-GCM. Passwords are bcrypt-hashed. Sessions use short-lived JWTs with single-use refresh rotation. Every login and report access is audit-logged, logs are PHI-redacted, and you can export or permanently delete everything from Settings.",
    behind: "Field-level envelope encryption under a deployment master key; audit_log + RefreshToken tables; sliding-window rate limiter; strict CORS; HSTS in production.",
  },
]

const STACK = [
  ["FastAPI", "https://fastapi.tiangolo.com/", "async Python API server — REST + Server-Sent Events, OpenAPI docs at /api/docs"],
  ["React 19", "https://react.dev/", "the entire frontend — public site and app — with Vite + TypeScript"],
  ["DOM + IntersectionObserver", "https://developer.mozilla.org/en-US/docs/Web/API/Intersection_Observer_API", "scroll-reveal animations, count-up stats, glassmorphism styling — no heavy UI libraries"],
  ["ChromaDB", "https://www.trychroma.com/", "vector store for the medical knowledge index"],
  ["sentence-transformers", "https://www.sbert.net/", "local embeddings (with HF-API and hashing fallbacks)"],
  ["SQLAlchemy + SQLite", "https://www.sqlalchemy.org/", "users, reports, chats, feedback, knowledge mirror, health events"],
  ["WHO · CDC · PubMed · OpenFDA", "https://open.fda.gov/", "live evidence feeds powering citations and the self-evolving loop"],
]

function DocAcc({ title, index, open, onToggle, children }: { title: string; index: number; open: boolean; onToggle: () => void; children: React.ReactNode }) {
  return (
    <div className={`doc-acc ${open ? "open" : ""}`}>
      <button onClick={onToggle} aria-expanded={open}>
        <span className="row" style={{ gap: 12 }}>
          <span className="serif" style={{ color: "var(--amber)", fontStyle: "italic", fontSize: "0.95rem" }}>{String(index + 1).padStart(2, "0")}</span>
          {title}
        </span>
        <span className="chev serif" style={{ fontSize: "1.4rem" }}>+</span>
      </button>
      <div className="acc-body"><div className="acc-inner">{children}</div></div>
    </div>
  )
}

export default function Docs() {
  const [body, setBody] = useState("")
  const [openAcc, setOpenAcc] = useState<number | null>(0)

  useEffect(() => {
    fetch("/api/content/docs")
      .then((r) => r.json())
      .then((d) => setBody(d.body_md || "# Docs unavailable\nThe content API did not return the documentation."))
      .catch(() => setBody("# Docs unavailable\nThe content API could not be reached."))
  }, [])

  return (
    <>
      <section className="hero" style={{ paddingBottom: 24 }}>
        <div className="wrap">
          <Reveal><span className="eyebrow">Documentation</span></Reveal>
          <Reveal delay={70}><h1>Drive Auscula <em className="amber">directly</em></h1></Reveal>
          <Reveal delay={130}>
            <p className="lead mt-2" style={{ maxWidth: "55ch" }}>
              Everything in the app, explained in plain language — plus the API reference.
              Interactive OpenAPI docs live at <a href="/api/docs" target="_blank" rel="noopener noreferrer">/api/docs</a>.
            </p>
          </Reveal>
        </div>
      </section>

      {/* diagrams */}
      <section className="section tight">
        <div className="wrap">
          <Reveal><h2>How the system fits together</h2></Reveal>
          <Reveal delay={100}><ArchitectureDiagram /></Reveal>
          <Reveal><h2 style={{ marginTop: 40 }}>From message to answer</h2></Reveal>
          <Reveal delay={100}><DataFlowDiagram /></Reveal>
        </div>
      </section>

      {/* features deep dive — click to expand */}
      <section className="section tight">
        <div className="wrap" style={{ maxWidth: 900 }}>
          <Reveal><span className="eyebrow">Every feature, explained simply</span></Reveal>
          <Reveal delay={80}><h2>What Auscula does — click any topic to expand it</h2></Reveal>
          <div className="mt-3">
            {FEATURES_DEEP.map((f, i) => (
              <DocAcc key={f.name} title={f.name} index={i}
                open={openAcc === i}
                onToggle={() => setOpenAcc(openAcc === i ? null : i)}>
                <p className="tagline">plain language</p>
                <p className="muted" style={{ fontSize: "0.97rem" }}>{f.plain}</p>
                <p className="small" style={{ marginBottom: 0, fontStyle: "italic" }}>Under the hood: {f.behind}</p>
              </DocAcc>
            ))}
          </div>
        </div>
      </section>

      {/* stack */}
      <section className="section tight">
        <div className="wrap">
          <Reveal><span className="eyebrow">Built with</span></Reveal>
          <Reveal delay={80}><h2>The stack</h2></Reveal>
          <div className="stack mt-2" style={{ maxWidth: 860 }}>
            {STACK.map(([name, url, why], i) => (
              <Reveal key={name} delay={i * 60}>
                <a href={url} target="_blank" rel="noopener noreferrer" className="card hoverable" style={{ display: "flex", justifyContent: "space-between", gap: 16, alignItems: "center", color: "inherit", padding: "16px 22px" }}>
                  <b style={{ minWidth: 200 }}>{name}</b>
                  <span className="small" style={{ flex: 1 }}>{why}</span>
                  <span className="serif" style={{ color: "var(--amber)" }}>↗</span>
                </a>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* API reference */}
      <section className="section tight">
        <div className="wrap" style={{ maxWidth: 860 }}>
          <Reveal><span className="eyebrow">API reference</span></Reveal>
          <Reveal delay={80}><h2>Endpoints &amp; quickstart</h2></Reveal>
          <div className="md mt-2" dangerouslySetInnerHTML={{ __html: renderMarkdown(body, { stripFirstH1: true }) }} />
        </div>
      </section>
    </>
  )
}
