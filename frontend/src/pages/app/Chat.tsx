import { useEffect, useRef, useState } from "react"
import { useSearchParams } from "react-router-dom"
import { Link } from "react-router-dom"
import { Icon, TierBadge, TriageBadge, VitalTrace } from "../../components/ui"
import { api, getUser, streamChat } from "../../lib/api"
import { md } from "../../lib/hooks"

type Msg = {
  id?: string
  role: "user" | "assistant"
  content: string
  meta?: {
    sections?: any
    triage?: any
    evidence?: { title: string; url: string; source: string; kind?: string }[]
    model?: any
    disclaimer?: string
    emergency?: boolean
  }
  pending?: boolean
}

type Thread = { id: string; title: string; updated_at: string }

export function Chat() {
  const [threads, setThreads] = useState<Thread[]>([])
  const [threadId, setThreadId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Msg[]>([])
  const [input, setInput] = useState("")
  const [streaming, setStreaming] = useState(false)
  const [stage, setStage] = useState("")
  const [streamText, setStreamText] = useState("")
  const [showProfile, setShowProfile] = useState(false)
  const [profile, setProfile] = useState({ age: "", sex: "", conditions: "", medications: "" })
  const [threadQuery, setThreadQuery] = useState("")
  const [msgHits, setMsgHits] = useState<{ thread_id: string; thread_title: string; snippet: string; role: string }[] | null>(null)
  const [listening, setListening] = useState(false)
  const recogRef = useRef<any>(null)
  const [digest, setDigest] = useState<any>(null)
  const [params, setParams] = useSearchParams()
  const bottom = useRef<HTMLDivElement>(null)
  const abortRef = useRef<AbortController | null>(null)
  const abortedRef = useRef(false)
  const streamTextRef = useRef("")

  useEffect(() => {
    api<{ threads: Thread[] }>("/api/chat/threads").then((d) => setThreads(d.threads)).catch(() => {})
    api<any>("/api/me/summary").then(setDigest).catch(() => {})
    const saved = localStorage.getItem("vl_profile")
    if (saved) setProfile({ ...profile, ...JSON.parse(saved) })
    const applyFamily = () => {
      try {
        const fam = JSON.parse(localStorage.getItem("vl_family") || "null")
        const member = fam?.list?.find((p: any) => p.id === fam?.activeId)
        if (member) {
          setProfile((p) => ({
            ...p,
            age: member.age || p.age,
            sex: member.sex || p.sex,
            conditions: member.conditions || p.conditions,
          }))
        }
      } catch { /* ignore */ }
    }
    applyFamily()
    window.addEventListener("vl-family-change", applyFamily)
    return () => window.removeEventListener("vl-family-change", applyFamily)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // deep link: /app/chat?q=... (⌘K "Ask Auscula") — send once on arrival
  const q = params.get("q")
  useEffect(() => {
    if (q && q.trim().length >= 4) {
      setInput(q)
      setParams({}, { replace: true })
      setTimeout(() => send(q), 400)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q])

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages, streamText])

  // server-side search across decrypted history (debounced, ≥2 chars)
  useEffect(() => {
    const q = threadQuery.trim()
    if (q.length < 2) { setMsgHits(null); return }
    const t = setTimeout(() => {
      api<{ hits: any[] }>(`/api/chat/search?q=${encodeURIComponent(q)}`)
        .then((d) => setMsgHits(d.hits))
        .catch(() => setMsgHits(null))
    }, 350)
    return () => clearTimeout(t)
  }, [threadQuery])

  async function renameThread(id: string, current: string) {
    const title = window.prompt("Rename conversation", current)
    if (!title || !title.trim()) return
    try {
      await api(`/api/chat/threads/${id}`, { method: "PATCH", body: JSON.stringify({ title: title.trim() }) })
      setThreads((prev) => prev.map((t) => (t.id === id ? { ...t, title: title.trim() } : t)))
    } catch { /* ignore */ }
  }

  async function openThread(id: string) {
    setThreadId(id)
    try {
      const d = await api<{ messages: Msg[] }>(`/api/chat/threads/${id}`)
      setMessages(d.messages)
    } catch {
      setMessages([])
    }
  }

  function newThread() {
    setThreadId(null)
    setMessages([])
    setStreamText("")
  }

  async function send(textArg?: string) {
    const text = (textArg ?? input).trim()
    if (!text || streaming) return
    if (textArg === undefined) setInput("")
    abortedRef.current = false
    setMessages((m) => [...m, { role: "user", content: text }])
    setStreaming(true)
    setStreamText("")
    streamTextRef.current = ""
    setStage("Connecting")

    const ctl = new AbortController()
    abortRef.current = ctl

    // try SSE first; fall back to JSON mode
    let gotFinal = false
    await streamChat(
      { message: text, thread_id: threadId, profile: cleanProfile(profile) },
      {
        onStatus: (s) => setStage(s),
        onDelta: (t) =>
          setStreamText((prev) => {
            streamTextRef.current = prev + t
            return streamTextRef.current
          }),
        onFinal: (payload) => {
          gotFinal = true
          setThreadId(payload.thread_id || threadId)
          setMessages((m) => [
            ...m,
            {
              role: "assistant",
              content: payload.answer_md,
              meta: {
                sections: payload.sections,
                triage: payload.triage,
                evidence: payload.evidence,
                model: payload.model,
                disclaimer: payload.disclaimer,
                emergency: payload.emergency,
              },
              id: payload.message_id,
            },
          ])
          setStreamText("")
          setStreaming(false)
          refreshThreads()
        },
        onError: async () => {
          if (gotFinal || abortedRef.current) return
          await jsonFallback(text)
        },
      },
      ctl.signal,
    )
    if (abortedRef.current && !gotFinal) {
      // user pressed stop — keep whatever streamed as a partial answer
      const partial = streamTextRef.current
      if (partial.trim()) {
        setMessages((m) => [...m, { role: "assistant", content: partial, meta: { partial: true } as any }])
      }
      setStreamText("")
      setStreaming(false)
      setStage("")
      return
    }
    if (!gotFinal) {
      // streamChat returned without final (connection issue) → JSON fallback
      await jsonFallback(text)
    }
    setStreaming(false)
    setStage("")
  }

  function stop() {
    abortedRef.current = true
    abortRef.current?.abort()
  }

  function toggleVoice() {
    if (listening) {
      recogRef.current?.stop()
      return
    }
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
    if (!SR) { alert("Voice input needs Chrome, Edge or Safari."); return }
    const recog = new SR()
    recog.lang = navigator.language || "en-US"
    recog.interimResults = true
    recog.continuous = false
    recog.onresult = (e: any) => {
      let text = ""
      for (const res of e.results) text += res[0].transcript
      setInput(text)
    }
    recog.onend = () => setListening(false)
    recog.onerror = () => setListening(false)
    recogRef.current = recog
    setListening(true)
    recog.start()
  }

  function speak(text: string, btn: HTMLButtonElement) {
    const synth = window.speechSynthesis
    if (!synth) return
    if (synth.speaking) { synth.cancel(); btn.classList.remove("on"); return }
    const plain = text
      .replace(/```[\s\S]*?```/g, " code block ")
      .replace(/[#*_`>\[\]()|-]/g, " ")
      .replace(/\s+/g, " ")
      .slice(0, 2200)
    const u = new SpeechSynthesisUtterance(plain)
    u.lang = navigator.language || "en-US"
    u.rate = 1
    u.onend = () => btn.classList.remove("on")
    btn.classList.add("on")
    synth.speak(u)
  }

  function regenerate() {
    if (streaming) return
    const msgs = [...messages]
    while (msgs.length && msgs[msgs.length - 1].role === "assistant") msgs.pop()
    const lastUser = msgs[msgs.length - 1]
    if (!lastUser || lastUser.role !== "user") return
    setMessages(msgs.slice(0, -1))
    setTimeout(() => send(lastUser.content), 30)
  }

  function exportThread() {
    if (!messages.length) return
    const title = threads.find((t) => t.id === threadId)?.title || "conversation"
    const body = messages
      .map((m) => (m.role === "user" ? `### You\n\n${m.content}` : `### Auscula\n\n${m.content}`))
      .join("\n\n---\n\n")
    const mdText = `# Auscula Vedastra — ${title}\n\n_Exported ${new Date().toLocaleString()} · informational only, not medical advice._\n\n${body}\n`
    const blob = new Blob([mdText], { type: "text/markdown" })
    const a = document.createElement("a")
    a.href = URL.createObjectURL(blob)
    a.download = `auscula-${new Date().toISOString().slice(0, 10)}.md`
    a.click()
    URL.revokeObjectURL(a.href)
  }

  async function jsonFallback(text: string) {
    try {
      const payload = await api<any>("/api/chat", {
        method: "POST",
        body: JSON.stringify({ message: text, thread_id: threadId, profile: cleanProfile(profile) }),
      })
      setThreadId(payload.thread_id)
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          content: payload.answer_md ?? payload.message?.content ?? "",
          meta: {
            sections: payload.sections,
            triage: payload.triage,
            evidence: payload.evidence,
            model: payload.model,
            disclaimer: payload.disclaimer,
            emergency: payload.emergency,
          },
          id: payload.message?.id,
        },
      ])
      refreshThreads()
    } catch (e: any) {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: `I hit an error reaching the engine: ${e.message}. Please try again — and if this is urgent, contact a doctor now.` },
      ])
    } finally {
      setStreaming(false)
      setStreamText("")
    }
  }

  async function refreshThreads() {
    try {
      const d = await api<{ threads: Thread[] }>("/api/chat/threads")
      setThreads(d.threads)
    } catch { /* ignore */ }
  }

  async function rate(messageId: string | undefined, rating: number, btn: HTMLButtonElement) {
    if (!messageId) return
    btn.classList.toggle("on")
    try {
      await api("/api/feedback", { method: "POST", body: JSON.stringify({ message_id: messageId, rating }) })
    } catch { /* ignore */ }
  }

  const user = getUser()

  const activeThread = threads.find((t) => t.id === threadId)

  return (
    <div className="chatgrid">
      <div className="chat-col">
        <div className="chat-header glass-up">
          <div className="row" style={{ gap: 10, minWidth: 0 }}>
            <span className="chat-header-icon">🫀</span>
            <b className="chat-title" title={activeThread?.title || "New conversation"}>
              {activeThread?.title || "New conversation"}
            </b>
          </div>
          <div className="row" style={{ gap: 8 }}>
            {messages.length > 0 && (
              <>
                <button className="btn ghost small" onClick={exportThread} title="Download as markdown">↓ .md</button>
                <button className="btn ghost small" onClick={regenerate} disabled={streaming} title="Regenerate last answer">↻</button>
              </>
            )}
          </div>
        </div>
        {messages.length === 0 && !streaming && (
          <Welcome onPick={(q) => { setInput(q); setTimeout(send, 30) }} name={user?.full_name?.split(" ")[0] || ""} digest={digest} />
        )}
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            <div className="who">
              <span className="av">{m.role === "assistant" ? "V" : (user?.full_name?.[0] || "Y")}</span>
              {m.role === "assistant" ? "Auscula" : "You"}
              {m.meta?.model && <TierBadge model={m.meta.model} />}
              {m.meta && m.meta.model?.react_steps?.length > 0 && (
                <span className="badge ghost" title={`ReAct agent actions: ${m.meta.model.react_steps.map((s: any) => s.action).join(" → ")}`}>
                  <Icon name="brain" size={12} /> reasoned in {m.meta.model.react_steps.length} step{m.meta.model.react_steps.length > 1 ? "s" : ""}
                </span>
              )}
              {m.meta?.triage?.urgency && <TriageBadge urgency={m.meta.triage.urgency} />}
            </div>
            <div className="bubble">
              <div className="md" dangerouslySetInnerHTML={{ __html: md(m.content) }} />
              {m.role === "assistant" && m.meta?.sections && (
                <Sections s={m.meta.sections} />
              )}
              {m.role === "assistant" && m.id && (
                <div className="msg-actions">
                  <div className="fb-group" role="group" aria-label="Rate this answer">
                    <button className="act" title="Helpful" onClick={(e) => rate(m.id!, 1, e.currentTarget)}>👍</button>
                    <button className="act down" title="Not helpful" onClick={(e) => rate(m.id!, -1, e.currentTarget)}>👎</button>
                  </div>
                  <span className="act-sep" aria-hidden />
                  <button
                    className="act copy"
                    title="Copy answer"
                    onClick={(e) => {
                      navigator.clipboard?.writeText(m.content)
                      const b = e.currentTarget
                      const lbl = b.querySelector(".lbl")
                      if (lbl) {
                        lbl.textContent = "Copied ✓"
                        b.classList.add("done")
                        setTimeout(() => { lbl.textContent = "Copy"; b.classList.remove("done") }, 1600)
                      }
                    }}
                  >
                    <Icon name="copy" size={13} /> <span className="lbl">Copy</span>
                  </button>
                  {i === messages.length - 1 && !streaming && (
                    <button className="act copy" title="Regenerate this answer" onClick={regenerate}>
                      ↻ <span className="lbl">Ask again</span>
                    </button>
                  )}
                  <button className="act copy speak" title="Read aloud" onClick={(e) => speak(m.content, e.currentTarget)}>
                    🔊 <span className="lbl">Listen</span>
                  </button>
                  <span className="saved-note"><Icon name="check" size={12} /> saved · encrypted</span>
                </div>
              )}
            </div>
            {m.role === "assistant" && m.meta?.evidence && m.meta.evidence.length > 0 && (
              <Evidence items={m.meta.evidence} />
            )}
          </div>
        ))}

        {streaming && (
          <div className="msg assistant">
            <div className="who"><span className="av">V</span> Auscula</div>
            <div className="bubble">
              {streamText ? (
                <div className="md" dangerouslySetInnerHTML={{ __html: md(streamText) }} />
              ) : (
                <div className="stage"><VitalTrace /> {stage}</div>
              )}
            </div>
          </div>
        )}
        <div ref={bottom} />

        <div className="composer chat-composer">
          <div className="box">
            <textarea
              placeholder="Describe symptoms, ask a follow-up, paste lab values…"
              value={input}
              rows={1}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault()
                  send()
                }
              }}
            />
            <button
              className={`btn ${listening ? "amber" : "outline"}`}
              onClick={toggleVoice}
              title={listening ? "Stop listening" : "Voice input"}
              aria-pressed={listening}
            >
              {listening ? "● REC" : "🎙"}
            </button>
            <button
              className={`btn ${streaming ? "outline" : "primary"}`}
              onClick={() => (streaming ? stop() : send())}
              disabled={!streaming && !input.trim()}
              title={streaming ? "Stop generating" : "Send"}
            >
              {streaming ? "■ Stop" : "Send →"}
            </button>
          </div>
          <div className="spread mt-1">
            <button className="chip" onClick={() => setShowProfile(!showProfile)}>
              {showProfile ? "Hide" : "Show"} health profile {profileSummary(profile) && <span>· {profileSummary(profile)}</span>}
            </button>
            <span className="small">AI can make mistakes — not a substitute for a doctor.</span>
          </div>
          {showProfile && (
            <div className="card flat mt-1" style={{ padding: 16 }}>
              <div className="grid cols-4">
                <div className="field" style={{ marginBottom: 0 }}>
                  <label>Age</label>
                  <input value={profile.age} onChange={(e) => setProfile({ ...profile, age: e.target.value })} placeholder="e.g. 34" />
                </div>
                <div className="field" style={{ marginBottom: 0 }}>
                  <label>Sex</label>
                  <select value={profile.sex} onChange={(e) => setProfile({ ...profile, sex: e.target.value })}>
                    <option value=""></option>
                    <option value="female">female</option>
                    <option value="male">male</option>
                    <option value="intersex">intersex</option>
                  </select>
                </div>
                <div className="field" style={{ marginBottom: 0 }}>
                  <label>Conditions</label>
                  <input value={profile.conditions} onChange={(e) => setProfile({ ...profile, conditions: e.target.value })} placeholder="e.g. asthma" />
                </div>
                <div className="field" style={{ marginBottom: 0 }}>
                  <label>Medications</label>
                  <input value={profile.medications} onChange={(e) => setProfile({ ...profile, medications: e.target.value })} placeholder="e.g. metformin" />
                </div>
              </div>
              <button
                className="btn small amber mt-1"
                onClick={() => localStorage.setItem("vl_profile", JSON.stringify(profile))}
              >
                Save profile
              </button>
            </div>
          )}
        </div>
      </div>

      <aside>
        <button className="btn primary" style={{ width: "100%" }} onClick={newThread}>+ New conversation</button>
        <input
          className="mt-2"
          placeholder="Search conversations…"
          value={threadQuery}
          onChange={(e) => setThreadQuery(e.target.value)}
          style={{
            width: "100%", padding: "8px 12px", fontSize: "0.85rem",
            border: "1.5px solid var(--hairline-strong)", borderRadius: 10,
            background: "var(--card)", color: "var(--ink)", outline: "none",
          }}
        />
        <div className="small mt-2" style={{ letterSpacing: "0.1em", textTransform: "uppercase", fontWeight: 800 }}>
          Recent {threads.length ? `· ${threads.length}` : ""}
        </div>
        <div className="stack mt-1" style={{ gap: 6 }}>
          {threads.length === 0 && <p className="small">Your conversations will appear here — encrypted at rest.</p>}
          {threads
            .filter((t) => t.title?.toLowerCase().includes(threadQuery.trim().toLowerCase()))
            .map((t) => (
            <div key={t.id} className={`thread-row ${t.id === threadId ? "active" : ""}`}>
              <button className="thread-btn" onClick={() => openThread(t.id)} title={t.title}>
                {t.title || "Untitled"}
              </button>
              <button
                className="thread-del"
                title="Rename conversation"
                aria-label={`Rename ${t.title}`}
                onClick={(e) => { e.stopPropagation(); renameThread(t.id, t.title || "") }}
                style={{ right: 30 }}
              >
                ✎
              </button>
              <button
                className="thread-del"
                title="Delete conversation"
                aria-label={`Delete ${t.title}`}
                onClick={async (e) => {
                  e.stopPropagation()
                  try {
                    await api(`/api/chat/threads/${t.id}`, { method: "DELETE" })
                    setThreads((prev) => prev.filter((x) => x.id !== t.id))
                    if (t.id === threadId) { setThreadId(null); setMessages([]) }
                  } catch { /* ignore */ }
                }}
              >
                ×
              </button>
            </div>
          ))}
        </div>
        {msgHits && msgHits.length > 0 && (
          <div className="mt-2">
            <div className="small" style={{ letterSpacing: "0.1em", textTransform: "uppercase", fontWeight: 800 }}>
              In messages ({msgHits.length})
            </div>
            <div className="stack" style={{ gap: 6 }}>
              {msgHits.slice(0, 6).map((h, i) => (
                <button
                  key={i}
                  className="thread-row"
                  style={{ textAlign: "left" }}
                  onClick={() => openThread(h.thread_id)}
                  title={h.snippet}
                >
                  <span style={{ padding: "8px 10px", fontSize: "0.78rem", color: "var(--ink-soft)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    <b style={{ color: "var(--pine)" }}>{h.thread_title.slice(0, 22)}</b> · {h.snippet.slice(0, 70)}
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.length > 0 && (
          <button className="btn outline small mt-2" style={{ width: "100%" }} onClick={exportThread}>
            ↓ Export conversation (.md)
          </button>
        )}
        <div className="card flat mt-3" style={{ padding: 16 }}>
          <div className="row" style={{ gap: 8 }}>
            <Icon name="report" size={16} /> <b style={{ fontSize: "0.9rem" }}>Have a report?</b>
          </div>
          <p className="small" style={{ margin: "8px 0" }}>Upload blood work, X-rays, discharge summaries — analysis reads them against your history.</p>
          <Link to="/app/reports" className="btn outline small" style={{ width: "100%" }}>Open reports →</Link>
        </div>
      </aside>
    </div>
  )
}

function cleanProfile(p: Record<string, string>) {
  return Object.fromEntries(Object.entries(p).filter(([, v]) => v && v.trim()))
}

function profileSummary(p: Record<string, string>) {
  return Object.values(p).filter(Boolean).slice(0, 2).join(", ")
}

function Welcome({ onPick, name, digest }: { onPick: (q: string) => void; name: string; digest: any }) {
  return (
    <div className="center" style={{ padding: "44px 10px" }}>
      <h2 style={{ fontSize: "clamp(1.5rem, 3vw, 2.1rem)" }}>
        {name ? `Hello, ${name}. ` : ""}What's going on <em className="accent">today?</em>
      </h2>
      <p className="muted" style={{ maxWidth: "50ch", margin: "12px auto" }}>
        Describe what you feel — duration, severity, anything unusual. I'll ground the answer in indexed
        medical knowledge and live evidence, and tell you honestly when a doctor should look at this.
      </p>
      {digest && (digest.reports > 0 || digest.messages > 0) && (
        <div className="row" style={{ justifyContent: "center", gap: 8, flexWrap: "wrap" }}>
          {digest.reports > 0 && (
            <span className="badge pine">
              {digest.reports} report{digest.reports > 1 ? "s" : ""} on file
              {digest.last_report_at ? ` · last ${new Date(digest.last_report_at).toLocaleDateString()}` : ""}
            </span>
          )}
          {digest.messages > 0 && <span className="badge ghost">{digest.messages} questions asked</span>}
          {(digest.latest_abnormal || []).slice(0, 2).map((x: any, i: number) => (
            <span key={i} className="badge amber" title={x.plain_language}>
              {x.parameter} {x.value} · {x.direction}
            </span>
          ))}
          {(digest.trends || []).slice(0, 2).map((tr: any, i: number) => (
            <span key={`t${i}`} className="badge sage">
              {tr.parameter} {tr.from} → {tr.to} ({tr.direction})
            </span>
          ))}
        </div>
      )}
      <div className="row mt-2" style={{ justifyContent: "center" }}>
        {[
          "Headache and stiff neck since morning",
          "Blood in my stool — should I worry?",
          "Persistent dry cough for 3 weeks",
          "Swollen ankle after a fall",
        ].map((q) => (
          <button key={q} className="chip" onClick={() => onPick(q)}>{q}</button>
        ))}
      </div>
    </div>
  )
}

function CauseItem({ c }: { c: any }) {
  if (typeof c === "string") return <li>{c}</li>
  return (
    <li style={{ marginBottom: 8 }}>
      {c.name}
      {c.likelihood && <span className="small" style={{ marginLeft: 6 }}>({String(c.likelihood).replace("_", " ")})</span>}
      {(c.medical_name || c.common_name) && (
        <div className="name-chips">
          {c.medical_name && <span className="chip-static">medical: <b>{c.medical_name}</b></span>}
          {c.common_name && c.common_name !== c.name && <span className="chip-static">common: <b>{c.common_name}</b></span>}
        </div>
      )}
      {c.what_it_is && <div className="small" style={{ margin: "2px 0" }}>{c.what_it_is}</div>}
      {c.why && <div className="small">{c.why}</div>}
    </li>
  )
}

function RemedyItem({ c: r }: { c: any }) {
  if (typeof r === "string") return <li>{r}</li>
  return (
    <li style={{ marginBottom: 8 }}>
      <b>{r.action}</b>
      {r.botanical_name && <span className="botanical"> · {r.botanical_name}</span>}
      {r.detail && <div className="small">{r.detail}</div>}
      {r.caution && <div className="small" style={{ color: "var(--amber)" }}>⚠ {r.caution}</div>}
    </li>
  )
}

function Sections({ s }: { s: any }) {
  if (!s) return null
  const blocks: [string, any, any][] = [
    ["Likely causes", s.likely_causes, CauseItem],
    ["Watch for", s.symptoms_to_watch, null],
    ["Gentle self-care", s.home_remedies, RemedyItem],
    ["Precautions", s.precautions, null],
    ["What recovery looks like", s.cure_path, null],
    ["Prevention", s.preventions, null],
    ["Medications often involved", s.medications_discussed, null],
    ["When to see a doctor", s.when_to_see_doctor, null],
    ["Ask your doctor", s.questions_for_doctor, null],
  ]
  const filled = blocks.filter(([, v]) => Array.isArray(v) && v.length > 0)
  if (!filled.length) return null
  return (
    <div className="sections">
      {filled.map(([title, items, Item]) => (
        <div key={title} className="sec-block">
          <h4>{title}</h4>
          <ul>
            {items.map((it: any, i: number) =>
              Item ? (
                <Item key={i} {...({ c: it } as any)} />
              ) : typeof it === "string" ? (
                <li key={i}>{it}</li>
              ) : it.trigger ? (
                <li key={i}>{it.trigger}{it.urgency ? <span className="small"> [{it.urgency}]</span> : null}</li>
              ) : (
                <li key={i}>{JSON.stringify(it)}</li>
              ),
            )}
          </ul>
        </div>
      ))}
      {s.confidence !== undefined && (
        <div className="small">Evidence confidence: {Math.round(Number(s.confidence) * 100)}%</div>
      )}
    </div>
  )
}

function Evidence({ items }: { items: { title: string; url: string; source: string }[] }) {
  const [open, setOpen] = useState(false)
  return (
    <div style={{ marginTop: 10 }}>
      <button className="chip" onClick={() => setOpen(!open)}>
        {open ? "▾" : "▸"} Evidence used ({items.length})
      </button>
      {open && (
        <div style={{ border: "1px solid var(--hairline)", borderRadius: 12, padding: "4px 16px", marginTop: 8, background: "var(--card)" }}>
          {items.map((ev, i) => (
            <div key={i} className="evidence-item">
              <a href={ev.url || undefined} target="_blank" rel="noopener noreferrer">
                <span className={`src ${ev.source}`} style={{ fontSize: "0.7rem", fontWeight: 800, letterSpacing: "0.08em", textTransform: "uppercase", marginRight: 8 }}>
                  {ev.source}
                </span>
                {ev.title || ev.url}
              </a>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default Chat
