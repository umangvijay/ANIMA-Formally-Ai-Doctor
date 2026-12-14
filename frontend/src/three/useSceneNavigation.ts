import { useCallback, useEffect, useRef, useState } from "react"

export const MIN_ZOOM = 0.7
export const MAX_ZOOM = 1.8
const clamp = (value: number) => Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, value))

/** Scene-only gestures. Form controls and browser zoom retain their native behavior. */
export function useSceneNavigation() {
  const [mobile, setMobile] = useState(() => window.matchMedia("(max-width: 760px), (pointer: coarse)").matches)
  useEffect(() => {
    const query = window.matchMedia("(max-width: 760px), (pointer: coarse)")
    const sync = () => setMobile(query.matches)
    query.addEventListener("change", sync)
    return () => query.removeEventListener("change", sync)
  }, [])
  const surface = useRef<HTMLDivElement>(null)
  const [zoom, setZoom] = useState(1)
  const [orbit, setOrbit] = useState(0)
  const reset = useCallback(() => { setZoom(1); setOrbit(0) }, [])
  const adjust = useCallback((amount: number) => setZoom(value => clamp(value + amount)), [])
  useEffect(() => {
    const element = surface.current
    if (!element) return
    const pointers = new Map<number, { x: number; y: number }>()
    let distance = 0
    let dragged = false
    const gap = () => {
      const [a,b] = [...pointers.values()]
      return a && b ? Math.hypot(a.x-b.x, a.y-b.y) : 0
    }
    const wheel = (event: WheelEvent) => {
      if (mobile) return
      if (event.ctrlKey || event.metaKey) return
      event.preventDefault()
      adjust(-Math.sign(event.deltaY) * 0.06)
    }
    const down = (event: PointerEvent) => {
      if (mobile) return
      if (event.pointerType === "mouse" && event.button !== 0) return
      if (!pointers.size) dragged = false
      pointers.set(event.pointerId, { x:event.clientX, y:event.clientY })
      distance = gap()
      // Window listeners preserve mesh click targets without pointer capture.
    }
    const move = (event: PointerEvent) => {
      const previous = pointers.get(event.pointerId)
      if (!previous) return
      const dx = event.clientX - previous.x
      const dy = event.clientY - previous.y
      pointers.set(event.pointerId, { x:event.clientX, y:event.clientY })
      if (pointers.size === 2) {
        const next = gap()
        if (distance > 0) adjust((next-distance) * 0.004)
        distance = next
        dragged = true
      } else if (Math.abs(dx) + Math.abs(dy) > 2) {
        setOrbit(value => Math.max(-0.55, Math.min(0.55, value + dx * 0.003)))
        dragged = true
      }
    }
    const up = (event: PointerEvent) => { pointers.delete(event.pointerId); distance = gap() }
    const click = (event: MouseEvent) => {
      if (dragged) { event.stopPropagation(); dragged = false }
    }
    const clear = () => { pointers.clear(); distance = 0 }
    const key = (event: KeyboardEvent) => {
      if (mobile) return
      if (event.target !== element) return
      if (["+", "=", "-", "0", "ArrowLeft", "ArrowRight"].includes(event.key)) event.preventDefault()
      if (event.key === "+" || event.key === "=") adjust(0.1)
      if (event.key === "-") adjust(-0.1)
      if (event.key === "0") reset()
      if (event.key === "ArrowLeft") setOrbit(value => Math.max(-0.55, value-0.08))
      if (event.key === "ArrowRight") setOrbit(value => Math.min(0.55, value+0.08))
    }
    element.addEventListener("wheel", wheel, { passive:false })
    element.addEventListener("pointerdown", down)
    element.addEventListener("click", click, true)
    element.addEventListener("keydown", key)
    window.addEventListener("pointermove", move)
    window.addEventListener("pointerup", up)
    window.addEventListener("pointercancel", up)
    window.addEventListener("blur", clear)
    return () => {
      element.removeEventListener("wheel", wheel)
      element.removeEventListener("pointerdown", down)
      element.removeEventListener("click", click, true)
      element.removeEventListener("keydown", key)
      window.removeEventListener("pointermove", move)
      window.removeEventListener("pointerup", up)
      window.removeEventListener("pointercancel", up)
      window.removeEventListener("blur", clear)
    }
  }, [adjust, reset, mobile])
  return { surface, zoom: mobile ? 1 : zoom, orbit: mobile ? 0 : orbit, reset, adjust, mobile }
}
