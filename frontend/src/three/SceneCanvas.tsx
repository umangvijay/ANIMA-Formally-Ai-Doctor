import { Suspense, lazy, useEffect, useState } from "react"
import type { PackId } from "./pack"

/* Capability hooks — the 2D sky map stays as the graceful fallback whenever
   WebGL is missing or the visitor prefers reduced motion. */
export function useWebGlOk(): boolean | null {
  const [ok, setOk] = useState<boolean | null>(null)
  useEffect(() => {
    try {
      const c = document.createElement("canvas")
      setOk(!!(c.getContext("webgl2") || c.getContext("webgl")))
    } catch {
      setOk(false)
    }
  }, [])
  return ok
}

export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(
    () => window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches ?? false,
  )
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)")
    const on = () => setReduced(mq.matches)
    mq.addEventListener("change", on)
    return () => mq.removeEventListener("change", on)
  }, [])
  return reduced
}

/* Light/dark awareness for scene materials — every scene renders differently
   on the ivory editorial theme vs its dark console theme. */
export function useDarkScene(): boolean {
  const [dark, setDark] = useState(
    () => document.documentElement.getAttribute("data-theme") === "dark",
  )
  useEffect(() => {
    const obs = new MutationObserver(() => {
      setDark(document.documentElement.getAttribute("data-theme") === "dark")
    })
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] })
    return () => obs.disconnect()
  }, [])
  return dark
}

const DeepScanScene = lazy(() => import("./DeepScanScene"))
const GardenScene = lazy(() => import("./GardenScene"))

/* Hosts the active 3D scene. Call sites guarantee WebGL capability;
   scenes are code-split so three.js never loads for incapable visitors.
   The canvas takes pointer events (drag-to-rotate); all UI floats above. */
export function SceneCanvas({ pack }: { pack: PackId }) {
  return (
    <div className="scene-host" aria-hidden>
      <Suspense fallback={null}>
        {pack === "deepscan" ? <DeepScanScene /> : <GardenScene />}
      </Suspense>
    </div>
  )
}

/* Shared scene input: eased mouse parallax + scroll progress (0..1 over the
   first viewport) + drag rotation. Pointer listeners live on window so the
   transparent canvas never blocks UI. */
export function useSceneInput() {
  const [input] = useState(() => ({
    mouse: { x: 0, y: 0 },
    scroll: 0,
    drag: 0, // accumulated horizontal drag rotation (radians)
    dragging: false,
  }))
  useEffect(() => {
    let lastX: number | null = null
    const onMouse = (e: MouseEvent) => {
      input.mouse.x = (e.clientX / window.innerWidth) * 2 - 1
      input.mouse.y = (e.clientY / window.innerHeight) * 2 - 1
      if (input.dragging && lastX !== null) input.drag += (e.clientX - lastX) * 0.006
      lastX = e.clientX
    }
    const onDown = (e: MouseEvent) => {
      if ((e.target as HTMLElement)?.tagName === "CANVAS") {
        input.dragging = true
        lastX = e.clientX
      }
    }
    const onUp = () => {
      input.dragging = false
      lastX = null
    }
    const onScroll = () => {
      input.scroll = Math.min(1, window.scrollY / Math.max(1, window.innerHeight))
    }
    window.addEventListener("mousemove", onMouse, { passive: true })
    window.addEventListener("mousedown", onDown, { passive: true })
    window.addEventListener("mouseup", onUp, { passive: true })
    window.addEventListener("scroll", onScroll, { passive: true })
    onScroll()
    return () => {
      window.removeEventListener("mousemove", onMouse)
      window.removeEventListener("mousedown", onDown)
      window.removeEventListener("mouseup", onUp)
      window.removeEventListener("scroll", onScroll)
    }
  }, [input])
  return input
}

/* Sweep-speed control store (0.5× / 1× / 2×) — a tiny external store the
   HUD chips write to and the scene reads every frame. */
export type SweepSpeed = 0.5 | 1 | 2
let sweepSpeed: SweepSpeed = 1
const sweepListeners = new Set<() => void>()
export const sweepStore = {
  get: () => sweepSpeed,
  set(v: SweepSpeed) {
    sweepSpeed = v
    sweepListeners.forEach((fn) => fn())
    window.dispatchEvent(new CustomEvent("vl-sweep-change", { detail: v }))
  },
  subscribe(fn: () => void) {
    sweepListeners.add(fn)
    return () => sweepListeners.delete(fn)
  },
}
