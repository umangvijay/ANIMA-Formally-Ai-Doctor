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

/* Light/dark awareness for scene materials — bloom that sings on the dark
   observatory would wash out the ivory editorial theme. */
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

const OrreryScene = lazy(() => import("./OrreryScene"))
const DeepScanScene = lazy(() => import("./DeepScanScene"))
const GardenScene = lazy(() => import("./GardenScene"))

/* Hosts the active 3D scene. Call sites guarantee WebGL capability;
   scenes are code-split so three.js never loads for incapable visitors. */
export function SceneCanvas({ pack }: { pack: PackId }) {
  return (
    <div className="scene-host" aria-hidden>
      <Suspense fallback={null}>
        {pack === "orrery" ? <OrreryScene /> : pack === "deepscan" ? <DeepScanScene /> : <GardenScene />}
      </Suspense>
    </div>
  )
}

/* Shared scene input: eased mouse parallax + scroll progress (0..1 over the
   first viewport). Canvas is pointer-transparent, so listeners live on window. */
export function useSceneInput() {
  const [input] = useState(() => ({
    mouse: { x: 0, y: 0 },
    scroll: 0,
  }))
  useEffect(() => {
    const onMouse = (e: MouseEvent) => {
      input.mouse.x = (e.clientX / window.innerWidth) * 2 - 1
      input.mouse.y = (e.clientY / window.innerHeight) * 2 - 1
    }
    const onScroll = () => {
      input.scroll = Math.min(1, window.scrollY / Math.max(1, window.innerHeight))
    }
    window.addEventListener("mousemove", onMouse, { passive: true })
    window.addEventListener("scroll", onScroll, { passive: true })
    onScroll()
    return () => {
      window.removeEventListener("mousemove", onMouse)
      window.removeEventListener("scroll", onScroll)
    }
  }, [input])
  return input
}
