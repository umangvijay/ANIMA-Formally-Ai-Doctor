import { useEffect, useState } from "react"
import { PACKS, getPack, setPack, type PackId } from "./pack"

/* Floating glass dock — switch the whole site's theme pack (tokens + 3D scene). */
export function ThemeDock() {
  const [pack, setLocal] = useState<PackId>(getPack())

  useEffect(() => {
    const onChange = (e: Event) => setLocal((e as CustomEvent<PackId>).detail)
    window.addEventListener("vl-pack-change", onChange)
    return () => window.removeEventListener("vl-pack-change", onChange)
  }, [])

  return (
    <div className="theme-dock" role="radiogroup" aria-label="Theme">
      <span className="dock-label">themes</span>
      {PACKS.map((p) => (
        <button
          key={p.id}
          className={`dock-btn ${pack === p.id ? "on" : ""}`}
          onClick={() => { setPack(p.id); setLocal(p.id) }}
          aria-pressed={pack === p.id}
          title={p.blurb}
        >
          <span className="dock-dot" style={{ background: p.hue, boxShadow: `0 0 8px ${p.hue}` }} />
          {p.name}
        </button>
      ))}
    </div>
  )
}
