import { Component, lazy, Suspense, useEffect, useState, useRef, type ReactNode } from "react"
import { Link } from "react-router-dom"
import { usePrefersReducedMotion, useWebGlOk } from "../three/SceneCanvas"

import { useSceneNavigation, MIN_ZOOM, MAX_ZOOM } from "../three/useSceneNavigation"

const WeaveScene = lazy(() => import("../three/BlueprintWeaveScene"))
export type SceneTelemetry = { shape: string; progress: number; phase: string }
export type SceneFocus = "chorus" | "planet" | "blueprint"

export default function Home() {
  const { surface, zoom, orbit, reset, adjust, mobile } = useSceneNavigation()
  const [controlsOpen, setControlsOpen] = useState(false)
  const webgl = useWebGlOk()
  const reduced = usePrefersReducedMotion()
  const [focus, setFocus] = useState<SceneFocus>("chorus")
  function selectFocus(value: SceneFocus) { setFocus(value); reset() }
  const [tempo, setTempo] = useState(() => {
    try { const n = Number(localStorage.getItem("auscula_tempo")); return n >= 40 && n <= 120 ? n : 72 } catch { return 72 }
  })
  const [telemetry, setTelemetry] = useState<SceneTelemetry>({ shape: "CARDIAC", progress: 67, phase: "TRANSFORMING" })
  const inspector = useRef<HTMLElement>(null)
  const [paused, setPaused] = useState(false)
  const [saved, setSaved] = useState(true)
  function changeTempo(value: number) {
    setTempo(value)
    try { localStorage.setItem("auscula_tempo", String(value)); setSaved(true) } catch { setSaved(false) }
  }
  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setFocus("chorus"); reset(); setControlsOpen(false) } }
    window.addEventListener("keydown", key)
    return () => window.removeEventListener("keydown", key)
  }, [reset])
  useEffect(() => {
    if (focus !== "chorus") inspector.current?.focus({ preventScroll: true })
  }, [focus])
  return (
    <section className={`auscula-world focus-${focus}`} aria-label="Auscula interactive listening room">
      <div ref={surface} className="auscula-scene" tabIndex={0} role="region" aria-label={mobile ? "3D listening room. Tap a model to inspect its signals." : "Interactive 3D world. Drag to orbit, scroll to zoom. Keyboard: plus, minus, arrows, zero to reset."}>
        {webgl ? <SceneBoundary><Suspense fallback={<div className="scene-loading">Tuning the room…</div>}>
          <WeaveScene focus={focus} onFocus={selectFocus} zoom={zoom} orbit={orbit} mobile={mobile} tempo={tempo} paused={paused || reduced} onTelemetry={setTelemetry} />
        </Suspense></SceneBoundary> : <StaticRoom />}
      </div>
      <div className="room-coordinate" aria-hidden>RESONA / 001 <span>THE LISTENING ROOM</span></div>
      {focus === "chorus" ? <div className="auscula-hero console-frame" tabIndex={0} aria-label="About Auscula">
        <div className="mono-label"><span className="pulse" /> RESONA · THE BODY, ALWAYS PLAYING</div>
        <h1>Hear what <br />your body <br />is <em>saying.</em></h1>
        <p>Every organ broadcasts. Auscula tunes in, separates the signals, and reads the one that changed — cited, graded, and remembered.</p>
        <div className="auscula-actions">
          <Link className="btn primary" to="/app/chat">JOIN THE CHORUS <span>↗</span></Link>
          <Link className="btn outline" to="/app/reports">OPEN THE ARCHIVE</Link>
        </div>
        <div className="hero-signals"><span>SIGNAL · 3 TIERS</span><span>SCENE · {tempo} BPM</span></div>
      </div>
      : <aside ref={inspector} tabIndex={-1} className="scene-inspector glass-strong console-frame" aria-label={`${focus} inspector`}>
        <div className="mono-label">RESONA / {focus === "planet" ? "01 · THE SOURCE" : "02 · THE PATTERN"}</div>
        <h2>{focus === "planet" ? "A world of signals." : "Intelligence takes shape."}</h2>
        <p>{focus === "planet" ? "Follow each luminous shuttle as it carries a thread from the planet into the living blueprint." : "One continuous thread. Three evolving forms. Watch the schematic draw, hold, and transform."}</p>
        <dl className="inspector-facts"><div><dt>FORM</dt><dd>{telemetry.shape}</dd></div><div><dt>THREADS</dt><dd>12</dd></div><div><dt>TEMPO</dt><dd>{tempo} BPM</dd></div><div><dt>MOTION</dt><dd>{paused || reduced ? "PAUSED" : telemetry.phase}</dd></div></dl>
        <div className="weave-progress" role="progressbar" aria-label="Blueprint cycle" aria-valuenow={telemetry.progress} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${telemetry.progress}%` }} /></div>
        <p className="inspector-note">Generative visual simulation · not a patient measurement</p>
        <button className="btn outline" onClick={() => selectFocus("chorus")}>← Return to the room</button>
      </aside>}
      <button className="scene-tools-toggle chip" aria-expanded={controlsOpen} aria-controls="room-tools" onClick={() => setControlsOpen(!controlsOpen)}>Tuning {controlsOpen ? "−" : "+"}</button>
      <aside id="room-tools" className={`room-controls glass console-frame ${controlsOpen ? "tools-open" : ""}`} aria-label="Scene controls">
        <div className="mono-label">TEMPO &amp; TUNING</div>
        <div className="tempo-value"><span>{tempo}</span> <small>BPM</small><i>◉</i></div>
        <label className="mono-label" htmlFor="scene-tempo">Animation tempo</label>
        <input id="scene-tempo" type="range" min="40" max="120" value={tempo} onChange={e => changeTempo(Number(e.target.value))} />
        <div className="tuning-buttons">
          <button aria-pressed={focus === "planet"} onClick={() => selectFocus("planet")}>PLANET ↗</button>
          <button aria-pressed={focus === "blueprint"} onClick={() => selectFocus("blueprint")}>BLUEPRINT ↗</button>
          <button aria-pressed={paused || reduced} disabled={reduced} onClick={() => setPaused(!paused)}>{paused || reduced ? "PAUSED" : "PAUSE Ⅱ"}</button>
        </div>
        <div className="save-status" role="status">{saved ? "✓ Tuning auto-saved" : "Tuning saved for this session"}</div>
      </aside>
      {!mobile && <div className="zoom-toolbar glass" role="group" aria-label="Camera zoom">
        <button onClick={() => adjust(-0.1)} disabled={zoom <= MIN_ZOOM} aria-label="Zoom out">−</button>
        <output aria-label="Zoom level">{Math.round(zoom * 100)}%</output>
        <button onClick={() => adjust(0.1)} disabled={zoom >= MAX_ZOOM} aria-label="Zoom in">+</button>
        <button onClick={reset} aria-label="Reset camera">↺</button>
      </div>
      }
      <div className="signal-cards" aria-label="Scene shortcuts">
        <button className="signal-card glass" onClick={() => selectFocus("planet")} aria-pressed={focus === "planet"}><span className="signal-glyph">◎</span><span><b>THE SOURCE</b><small>Explore the woven planet</small></span><span>↗</span></button>
        <button className="signal-card glass" onClick={() => selectFocus("blueprint")} aria-pressed={focus === "blueprint"}><span className="signal-glyph">⌘</span><span><b>LIVING BLUEPRINT</b><small>{telemetry.shape.toLowerCase()} · evolving form</small></span><span>↗</span></button>
      </div>
      <div className="weave-caption"><span className="pulse" /> {telemetry.shape} / {paused || reduced ? "PAUSED" : telemetry.phase}<div>THREAD → FORM → TRANSFORM · {telemetry.progress}%</div></div>
      {focus !== "chorus" && <button className="reset-room chip" onClick={() => selectFocus("chorus")}>← Whole room <kbd>Esc</kbd></button>}
      <div className="room-floor">
        <nav aria-label="Room navigation"><button className={focus === "chorus" ? "active" : ""} onClick={() => selectFocus("chorus")}>CHORUS</button><Link to="/features">SCORES</Link><Link to="/app/reports">ARCHIVE</Link><Link to="/blog">REEL</Link></nav>
        <span className="room-instruction">{webgl ? (mobile ? "Tap a model to inspect" : "Drag to orbit · scroll to zoom") : "Static preview · WebGL unavailable"}</span>
        <span className="room-frequency">{(tempo / 60).toFixed(1)} HZ · VISUAL SIMULATION</span>
      </div>
    </section>
  )
}

function StaticRoom() {
  return <div className="auscula-fallback" aria-hidden><div className="fallback-planet" /><div className="fallback-blueprint">✧</div></div>
}
class SceneBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  render() { return this.state.failed ? <><StaticRoom /><span className="scene-loading">Static room · 3D unavailable</span></> : this.props.children }
}
