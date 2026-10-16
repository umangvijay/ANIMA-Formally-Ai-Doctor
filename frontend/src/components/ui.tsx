import { useEffect, useRef, useState, type ReactNode } from "react"


/* ==========================================================================
   VitalSkyMap — the hero "medical observatory" canvas.
   A RECTANGULAR sky map (no orbits, no rings): a faint survey grid, six
   medical zone rectangles (cardiac, metabolic, immune…), topic nodes plotted
   inside each zone, thin luminous links between zones and their signals,
   an amber scanning sweep line, and mouse-reactive parallax.
   Theme-aware · DPR-aware · honors prefers-reduced-motion.
   ========================================================================== */

type Zone = { name: string; cx: number; cy: number; w: number; h: number; topics: string[] }

const ZONES: Zone[] = [
  { name: "CARDIAC",    cx: 0.155, cy: 0.30, w: 0.175, h: 0.24, topics: ["ARRHYTHMIA", "HYPERTENSION", "TROPONIN", "CHOLESTEROL"] },
  { name: "METABOLIC",  cx: 0.455, cy: 0.20, w: 0.19,  h: 0.22, topics: ["GLUCOSE", "HBA1C", "LIPIDS", "THYROID"] },
  { name: "IMMUNE",     cx: 0.775, cy: 0.30, w: 0.17,  h: 0.24, topics: ["INFLAMMATION", "CRP", "FERRITIN", "IMMUNITY"] },
  { name: "PULMONARY",  cx: 0.235, cy: 0.70, w: 0.175, h: 0.24, topics: ["SPO2", "RESPIRATION", "ASTHMA", "SLEEP"] },
  { name: "RENAL",      cx: 0.545, cy: 0.76, w: 0.18,  h: 0.22, topics: ["CREATININE", "EGFR", "ELECTROLYTES", "UREA"] },
  { name: "HEPATIC",    cx: 0.835, cy: 0.70, w: 0.16,  h: 0.24, topics: ["BILIRUBIN", "LFT", "ENZYMES", "ALBUMIN"] },
]

type SkyNode = { x: number; y: number; r: number; label?: string; zone: number; seed: number }

export function VitalSkyMap({ className = "" }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas: HTMLCanvasElement | null = ref.current
    if (!canvas) return
    const ctx = canvas.getContext("2d")
    if (!ctx) return
    const host = canvas.parentElement ?? canvas
    const cv: HTMLCanvasElement = canvas

    const dpr = Math.min(2, window.devicePixelRatio || 1)
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches ?? false

    let w = 0, h = 0, raf = 0
    let nodes: SkyNode[] = []
    const mouse = { tx: 0.5, ty: 0.5, x: 0.5, y: 0.5, inside: false } // normalized, eased

    /* deterministic pseudo-random per node so layout is stable across resizes */
    function jitter(seed: number, salt: number) {
      const s = Math.sin(seed * 127.1 + salt * 311.7) * 43758.5453
      return (s - Math.floor(s)) * 2 - 1 // -1..1
    }

    function layout() {
      const rect = host.getBoundingClientRect()
      w = Math.max(1, rect.width)
      h = Math.max(1, rect.height)
      cv.width = Math.round(w * dpr)
      cv.height = Math.round(h * dpr)
      ctx!.setTransform(dpr, 0, 0, dpr, 0, 0)
      nodes = []
      ZONES.forEach((z, zi) => {
        z.topics.forEach((t, ni) => {
          const seed = zi * 10 + ni + 1
          // golden-angle-ish scatter inside the zone rectangle (never an orbit)
          const jx = jitter(seed, 1) * 0.36
          const jy = jitter(seed, 2) * 0.30
          nodes.push({
            x: (z.cx + jx * z.w) * w,
            y: (z.cy + jy * z.h) * h,
            r: ni === 0 ? 3.1 : 1.9 + Math.abs(jitter(seed, 3)) * 0.9,
            label: ni === 0 ? t : ni === 2 && w > 760 ? t : undefined,
            zone: zi,
            seed,
          })
        })
      })
    }

    function themeColors() {
      const dark = document.documentElement.getAttribute("data-theme") === "dark"
      return dark
        ? {
            grid: "rgba(120, 170, 148, 0.07)",
            gridBold: "rgba(120, 170, 148, 0.11)",
            zone: "rgba(120, 170, 148, 0.16)",
            zoneLabel: "rgba(168, 181, 172, 0.85)",
            link: "rgba(78, 201, 169, 0.20)",
            trunk: "rgba(78, 201, 169, 0.30)",
            node: "rgba(110, 214, 184, 0.85)",
            nodeLabel: "rgba(196, 226, 210, 0.9)",
            glow: "rgba(232, 162, 75, 0.95)",
            sweep: "rgba(232, 162, 75, 0.5)",
            sweepBand: "rgba(232, 162, 75, 0.055)",
          }
        : {
            grid: "rgba(20, 88, 74, 0.055)",
            gridBold: "rgba(20, 88, 74, 0.09)",
            zone: "rgba(20, 88, 74, 0.14)",
            zoneLabel: "rgba(85, 100, 94, 0.9)",
            link: "rgba(20, 88, 74, 0.13)",
            trunk: "rgba(20, 88, 74, 0.22)",
            node: "rgba(20, 88, 74, 0.65)",
            nodeLabel: "rgba(20, 88, 74, 0.85)",
            glow: "rgba(199, 126, 50, 0.95)",
            sweep: "rgba(199, 126, 50, 0.45)",
            sweepBand: "rgba(199, 126, 50, 0.05)",
          }
    }

    function draw(time: number) {
      const C = themeColors()
      ctx!.clearRect(0, 0, w, h)

      // eased parallax
      mouse.x += (mouse.tx - mouse.x) * 0.06
      mouse.y += (mouse.ty - mouse.y) * 0.06
      const px = (mouse.x - 0.5) * (mouse.inside ? 18 : 0)
      const py = (mouse.y - 0.5) * (mouse.inside ? 12 : 0)

      ctx!.save()
      ctx!.translate(px, py)

      /* survey grid */
      const step = 64
      ctx!.lineWidth = 1
      for (let gx = step; gx < w; gx += step) {
        ctx!.strokeStyle = gx % (step * 4) === 0 ? C.gridBold : C.grid
        ctx!.beginPath(); ctx!.moveTo(gx, 0); ctx!.lineTo(gx, h); ctx!.stroke()
      }
      for (let gy = step; gy < h; gy += step) {
        ctx!.strokeStyle = gy % (step * 4) === 0 ? C.gridBold : C.grid
        ctx!.beginPath(); ctx!.moveTo(0, gy); ctx!.lineTo(w, gy); ctx!.stroke()
      }

      /* zone rectangles + labels */
      ctx!.font = "600 8.5px 'IBM Plex Mono', monospace"
      ZONES.forEach((z, zi) => {
        const zx = (z.cx - z.w / 2) * w
        const zy = (z.cy - z.h / 2) * h
        const zw = z.w * w
        const zh = z.h * h
        ctx!.strokeStyle = C.zone
        ctx!.setLineDash([5, 6])
        ctx!.lineWidth = 1
        if (typeof ctx!.roundRect === "function") {
          ctx!.beginPath(); ctx!.roundRect(zx, zy, zw, zh, 10); ctx!.stroke()
        } else {
          ctx!.strokeRect(zx, zy, zw, zh)
        }
        ctx!.setLineDash([])
        ctx!.fillStyle = C.zoneLabel
        ctx!.textBaseline = "alphabetic"
        const t = time / 1000
        const blink = reduced ? 1 : 0.55 + 0.45 * Math.abs(Math.sin(t * 0.8 + zi))
        ctx!.globalAlpha = blink
        ctx!.fillText(`0${zi + 1} · ${z.name}`, zx + 9, zy + 15)
        ctx!.globalAlpha = 1
      })

      /* trunk links between zone hubs (the "constellation trunk") */
      ctx!.strokeStyle = C.trunk
      ctx!.lineWidth = 1
      ctx!.beginPath()
      const hub = (i: number) => [ZONES[i].cx * w, ZONES[i].cy * h]
      const trunkPath = [0, 1, 2, 5, 4, 3, 0]
      trunkPath.forEach((zi, i) => {
        const [x1, y1] = hub(zi)
        const [x2, y2] = hub(trunkPath[(i + 1) % trunkPath.length])
        const mx = (x1 + x2) / 2 + jitter(zi, 9) * 26
        const my = (y1 + y2) / 2 + jitter(zi, 8) * 26
        if (i === 0) ctx!.moveTo(x1, y1)
        ctx!.quadraticCurveTo(mx, my, x2, y2)
      })
      ctx!.stroke()

      /* node → hub links */
      const t = time / 1000
      for (const n of nodes) {
        const [hx, hy] = [ZONES[n.zone].cx * w, ZONES[n.zone].cy * h]
        const breathe = reduced ? 0.5 : 0.35 + 0.25 * Math.sin(t * 0.9 + n.seed * 2.1)
        ctx!.strokeStyle = C.link
        ctx!.globalAlpha = breathe
        ctx!.beginPath()
        ctx!.moveTo(hx, hy)
        ctx!.lineTo(n.x, n.y)
        ctx!.stroke()
      }
      ctx!.globalAlpha = 1

      /* sweep line */
      const period = 7.5
      const sweepY = reduced ? h * 0.42 : (((t / period) % 1.25) - 0.125) * (h + 160) - 80
      const band = ctx!.createLinearGradient(0, sweepY - 70, 0, sweepY)
      band.addColorStop(0, "rgba(0,0,0,0)")
      band.addColorStop(1, C.sweepBand)
      ctx!.fillStyle = band
      ctx!.fillRect(0, sweepY - 70, w, 70)
      ctx!.strokeStyle = C.sweep
      ctx!.lineWidth = 1.4
      ctx!.beginPath(); ctx!.moveTo(0, sweepY); ctx!.lineTo(w, sweepY); ctx!.stroke()

      /* nodes (+ labels, + cursor/sweep glow) */
      for (const n of nodes) {
        const dm = mouse.inside ? Math.hypot(n.x - mouse.x * w - px, n.y - mouse.y * h - py) : 9999
        const nearCursor = dm < 120 ? 1 - dm / 120 : 0
        const nearSweep = Math.abs(n.y - sweepY) < 34 ? 1 - Math.abs(n.y - sweepY) / 34 : 0
        const lit = Math.max(nearCursor, reduced ? 0 : nearSweep * 0.9)
        const breathe = reduced ? 1 : 0.86 + 0.14 * Math.sin(t * 1.3 + n.seed)

        ctx!.beginPath()
        ctx!.fillStyle = lit > 0.25 ? C.glow : C.node
        ctx!.arc(n.x, n.y, n.r * breathe + lit * 2.4, 0, Math.PI * 2)
        ctx!.fill()

        if (n.label) {
          ctx!.font = "500 8.5px 'IBM Plex Mono', monospace"
          ctx!.fillStyle = lit > 0.25 ? C.glow : C.nodeLabel
          ctx!.fillText(n.label, n.x + 8, n.y - 7)
        }
      }

      ctx!.restore()
    }

    function frame(time: number) {
      draw(time)
      raf = requestAnimationFrame(frame)
    }

    function onMove(e: MouseEvent) {
      const rect = host.getBoundingClientRect()
      mouse.tx = (e.clientX - rect.left) / rect.width
      mouse.ty = (e.clientY - rect.top) / rect.height
      mouse.inside = true
    }
    function onLeave() { mouse.inside = false; mouse.tx = 0.5; mouse.ty = 0.5 }

    layout()
    if (reduced) {
      draw(4000) // single static frame — no animation loop
    } else {
      raf = requestAnimationFrame(frame)
    }
    const ro = new ResizeObserver(() => {
      layout()
      if (reduced) draw(4000)
    })
    ro.observe(host)
    host.addEventListener("mousemove", onMove)
    host.addEventListener("mouseleave", onLeave)
    return () => {
      cancelAnimationFrame(raf)
      ro.disconnect()
      host.removeEventListener("mousemove", onMove)
      host.removeEventListener("mouseleave", onLeave)
    }
  }, [])

  return <canvas ref={ref} className={`skymap ${className}`} aria-hidden />
}

/* VitalSpark — a tiny, contained ECG sparkline (used inside module headers). */
export function VitalSpark({ width = 64, height = 22 }: { width?: number; height?: number }) {
  return (
    <svg width={width} height={height} viewBox="0 0 64 22" fill="none" aria-hidden style={{ flexShrink: 0 }}>
      <polyline
        points="0,13 14,13 19,13 23,4 28,19 32,13 44,13 48,8 52,13 64,13"
        stroke="#C77E32" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"
      >
        <animate attributeName="stroke-dasharray" values="0 90; 90 0; 90 0" dur="3.2s" repeatCount="indefinite" />
      </polyline>
    </svg>
  )
}

/* VitalTrace — the loading state everywhere (replaces the old spinning circle):
   a live ECG trace that draws itself, with a warm traveling highlight. */
export function VitalTrace({ width = 44, height = 18 }: { width?: number; height?: number }) {
  return (
    <svg width={width} height={height} viewBox="0 0 44 18" fill="none" aria-hidden style={{ flexShrink: 0 }}>
      <polyline
        points="1,9 10,9 14,3 19,15 23,9 33,9 36,6 39,9 43,9"
        stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"
        strokeDasharray="60" strokeDashoffset="60"
      >
        <animate attributeName="stroke-dashoffset" values="60;0;0" keyTimes="0;0.45;1" dur="1.5s" repeatCount="indefinite" />
        <animate attributeName="opacity" values="0.9;0.9;0.35;0.9" keyTimes="0;0.45;0.75;1" dur="1.5s" repeatCount="indefinite" />
      </polyline>
      <circle r="2" fill="var(--amber, #E8A24B)">
        <animate attributeName="cx" values="1;10;14;19;23;33;36;39;43" keyTimes="0;0.22;0.3;0.42;0.5;0.72;0.8;0.88;1" dur="1.5s" repeatCount="indefinite" />
        <animate attributeName="cy" values="9;9;3;15;9;9;6;9;9" keyTimes="0;0.22;0.3;0.42;0.5;0.72;0.8;0.88;1" dur="1.5s" repeatCount="indefinite" />
      </circle>
    </svg>
  )
}

/* Scroll-reveal: children fade/slide in when they enter the viewport. */
export function Reveal({
  children,
  delay = 0,
  variant = "up",
  as: Tag = "div",
  className = "",
  style,
}: {
  children: ReactNode
  delay?: number
  variant?: "up" | "left" | "right" | "zoom" | "blur"
  as?: any
  className?: string
  style?: React.CSSProperties
}) {
  const ref = useRef<HTMLElement | null>(null)
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) {
            setVisible(true)
            io.disconnect()
          }
        }
      },
      { threshold: 0.12, rootMargin: "0px 0px -40px 0px" },
    )
    io.observe(el)
    return () => io.disconnect()
  }, [])

  return (
    <Tag
      ref={ref as any}
      className={`reveal ${variant !== "up" ? variant : ""} ${visible ? "visible" : ""} ${className}`}
      style={{ ...style, ["--reveal-delay" as any]: `${delay}ms` }}
    >
      {children}
    </Tag>
  )
}

/* Animated number count-up when scrolled into view. */
export function CountUp({ to, suffix = "", duration = 1400 }: { to: number; suffix?: string; duration?: number }) {
  const ref = useRef<HTMLSpanElement>(null)
  const [val, setVal] = useState(0)
  const started = useRef(false)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const io = new IntersectionObserver((entries) => {
      if (entries[0].isIntersecting && !started.current) {
        started.current = true
        const t0 = performance.now()
        const tick = (t: number) => {
          const p = Math.min(1, (t - t0) / duration)
          const eased = 1 - Math.pow(1 - p, 3)
          setVal(Math.round(to * eased))
          if (p < 1) requestAnimationFrame(tick)
        }
        requestAnimationFrame(tick)
      }
    }, { threshold: 0.4 })
    io.observe(el)
    return () => io.disconnect()
  }, [to, duration])

  return <span ref={ref}>{val}{suffix}</span>
}

/* Brand mark — a lens reticle with the vital pulse. No rings, no orbits. */
export function Logo({ size = 30, light = false }: { size?: number; light?: boolean }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      <rect x="2" y="2" width="60" height="60" rx="16" fill={light ? "#f6f1e7" : "#14584A"} />
      {/* viewfinder ticks */}
      <path d="M32 9v7M32 48v7M9 32h7M48 32h7" stroke={light ? "#14584A" : "#F7F3EC"} strokeWidth="2.5" strokeLinecap="round" opacity="0.5" />
      {/* focal point */}
      <circle cx="32" cy="32" r="3" fill="#E8A24B" />
      {/* the pulse */}
      <polyline points="15,32 24,32 28,23 35,41 39,32 49,32" fill="none" stroke="#E8A24B" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

/* 3D tilt glass card — perspective tilt + cursor spotlight + glare.
   The spotlight position is published as --mx/--my so CSS can draw the glow. */
export function TiltCard({ children, className = "", maxTilt = 7, style }: { children: ReactNode; className?: string; maxTilt?: number; style?: React.CSSProperties }) {
  const ref = useRef<HTMLDivElement>(null)

  function onMove(e: React.MouseEvent) {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) return
    const el = ref.current
    if (!el) return
    const rect = el.getBoundingClientRect()
    const px = (e.clientX - rect.left) / rect.width - 0.5
    const py = (e.clientY - rect.top) / rect.height - 0.5
    el.style.transform = `perspective(1000px) rotateY(${px * maxTilt}deg) rotateX(${-py * maxTilt}deg) translateY(-5px)`
    el.style.setProperty("--mx", `${(px + 0.5) * 100}%`)
    el.style.setProperty("--my", `${(py + 0.5) * 100}%`)
    el.style.setProperty("--glare-x", `${(px + 0.5) * 100}%`)
    el.style.setProperty("--glare-y", `${(py + 0.5) * 100}%`)
  }
  function onLeave() {
    const el = ref.current
    if (el) el.style.transform = ""
  }

  return (
    <div ref={ref} style={style} className={`tilt-card ${className}`} onMouseMove={onMove} onMouseLeave={onLeave}>
      <div className="tilt-glare" />
      {children}
    </div>
  )
}

/* Aurora — three slowly-breathing color fields behind the hero/auth panels.
   Pure CSS animation (GPU transforms), theme-aware, honors reduced motion. */
export function Aurora({ className = "" }: { className?: string }) {
  return (
    <div className={`aurora ${className}`} aria-hidden>
      <span className="a-blob a1" />
      <span className="a-blob a2" />
      <span className="a-blob a3" />
      <span className="a-grain" />
    </div>
  )
}

/* ScrollProgress — a hairline gradient bar tracking page scroll. */
export function ScrollProgress() {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let raf = 0
    const onScroll = () => {
      cancelAnimationFrame(raf)
      raf = requestAnimationFrame(() => {
        const el = ref.current
        if (!el) return
        const max = document.documentElement.scrollHeight - window.innerHeight
        const pct = max > 0 ? Math.min(100, (window.scrollY / max) * 100) : 0
        el.style.width = `${pct}%`
        el.style.opacity = pct > 1 ? "1" : "0"
      })
    }
    onScroll()
    window.addEventListener("scroll", onScroll, { passive: true })
    window.addEventListener("resize", onScroll)
    return () => {
      cancelAnimationFrame(raf)
      window.removeEventListener("scroll", onScroll)
      window.removeEventListener("resize", onScroll)
    }
  }, [])

  return <div className="scroll-progress" ref={ref} aria-hidden />
}

/* BackToTop — floating glass disc that appears after scrolling. */
export function BackToTop() {
  const [show, setShow] = useState(false)

  useEffect(() => {
    const onScroll = () => setShow(window.scrollY > 700)
    onScroll()
    window.addEventListener("scroll", onScroll, { passive: true })
    return () => window.removeEventListener("scroll", onScroll)
  }, [])

  return (
    <button
      className={`backtotop ${show ? "show" : ""}`}
      aria-label="Back to top"
      onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
    >
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d="M12 19V5M5 12l7-7 7 7" />
      </svg>
    </button>
  )
}

const paths: Record<string, string> = {
  chat: "M4 5h16v11H8l-4 4V5z",
  report: "M6 2h9l5 5v15H6V2zm9 0v5h5M9 13h8M9 17h6",
  trend: "M3 17l6-6 4 4 8-8M15 7h6v6",
  globe: "M12 3a9 9 0 100 18 9 9 0 000-18zm-9 9h18M12 3c2.5 2.6 4 5.6 4 9s-1.5 6.4-4 9c-2.5-2.6-4-5.6-4-9s1.5-6.4 4-9z",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z",
  brain: "M9 4a3 3 0 00-3 3 3 3 0 00-2 3 3 3 0 001 2.3A3 3 0 008 18a3 3 0 004 1V5a3 3 0 00-3-1zm6 0a3 3 0 013 3 3 3 0 012 3 3 3 0 01-1 2.3A3 3 0 0116 18a3 3 0 01-4 1",
  pulse: "M3 12h4l2-6 4 12 2-6h6",
  heart: "M12 21s-8-5.3-8-11a4.6 4.6 0 018-3 4.6 4.6 0 018 3c0 5.7-8 11-8 11z",
  doc: "M7 3h7l4 4v14H7V3zm7 0v4h4",
  users: "M8 11a3.5 3.5 0 100-7 3.5 3.5 0 000 7zm8 0a3 3 0 100-6 3 3 0 000 6zM2 20c0-3 3-5 6-5s6 2 6 5m2-5c2.8 0 6 1.7 6 5",
  home: "M4 11l8-7 8 7v9h-5v-6h-6v6H4v-9z",
  key: "M14 10a4 4 0 10-4 4l1.5-1.5L13 14l1.5-1.5L16 14l3-3-5-1z",
  status: "M12 3a9 9 0 109 9h-9V3z",
  settings: "M12 8a4 4 0 100 8 4 4 0 000-8zm8 4l2 1-2 4-2-.6a8 8 0 01-2 1.2L15.6 20h-4l-.4-2.4a8 8 0 01-2-1.2L7 17l-2-4 2-1.6A8 8 0 017 9L4.8 8 6.8 4l2.4.6a8 8 0 012-1.2L12 3l.8 2.4",
  menu: "M4 7h16M4 12h16M4 17h16",
  close: "M6 6l12 12M18 6L6 18",
  sun: "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4l1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4m11.4-11.4l1.4-1.4",
  moon: "M20 14.5A8.5 8.5 0 019.5 4a8.5 8.5 0 1010.5 10.5z",
  link: "M10 14a5 5 0 007.5.5l3-3a5 5 0 00-7-7l-1.7 1.7M14 10a5 5 0 00-7.5-.5l-3 3a5 5 0 007 7l1.7-1.7",
  copy: "M8 8h12v12H8zM8 8V4h12v12h-4",
  mail: "M3 6h18v12H3zM3 7l9 6 9-6",
  flask: "M9 3h6M10 3v6l-5.5 9A2 2 0 006.2 21h11.6a2 2 0 001.7-3L14 9V3",
  lock: "M6 11h12v10H6zM9 11V7a3 3 0 016 0v4",
  layers: "M12 3l9 5-9 5-9-5 9-5zm9 10l-9 5-9-5 9-5z",
  zap: "M13 2L4 14h6l-1 8 9-12h-6l1-8z",
  check: "M4 12l5 5L20 7",
}

export function Icon({ name, size = 20 }: { name: keyof typeof paths | string; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={paths[name] || paths.doc} />
    </svg>
  )
}

export function TriageBadge({ urgency }: { urgency: string }) {
  const map: Record<string, [string, string]> = {
    self_care: ["self-care", "sage"],
    routine: ["routine", "pine"],
    soon: ["see a doctor soon", "amber"],
    urgent: ["urgent — see a doctor", "clay"],
    emergency: ["emergency", "clay"],
  }
  const [label, color] = map[urgency] || map.routine
  return <span className={`badge ${color}`}>{label}</span>
}

export function TierBadge({ model }: { model: { provider?: string; tier?: number } }) {
  const provider = model?.provider || "local"
  const tier = model?.tier ?? 3
  const known = ["gemini", "hf", "local", "safety-layer", "guardrail-layer"].includes(provider)
  if (!known) return null
  const label = tier === 0 ? provider : `tier ${tier} · ${provider}`
  return (
    <span className="badge ghost" title={`Answered by the ${provider} provider`}>
      <Icon name="status" size={12} /> {label}
    </span>
  )
}
