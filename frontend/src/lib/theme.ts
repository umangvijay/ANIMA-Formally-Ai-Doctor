/* Dark/light theme: applies data-theme to <html>, persists and synchronizes every mounted control. */
import { useCallback, useEffect, useState } from "react"

export type Theme = "light" | "dark"

function initial(): Theme {
  try {
    const saved = localStorage.getItem("vl_theme")
    if (saved === "light" || saved === "dark") return saved
  } catch { /* Storage may be disabled. */ }
  return "dark"
}
export function useTheme() {
  const [theme, setTheme] = useState<Theme>(initial)
  useEffect(() => {
    const sync = () => {
      const next = document.documentElement.dataset.theme === "light" ? "light" : "dark"
      setTheme(next)
      document.querySelector('meta[name="theme-color"]')?.setAttribute("content", next === "dark" ? "#05070a" : "#edf5f8")
    }
    const storage = (e: StorageEvent) => {
      if (e.key === "vl_theme") {
        document.documentElement.dataset.theme = e.newValue === "light" ? "light" : "dark"
        window.dispatchEvent(new Event("auscula-theme"))
      }
    }
    document.documentElement.dataset.theme = initial()
    sync()
    window.addEventListener("auscula-theme", sync)
    window.addEventListener("storage", storage)
    return () => { window.removeEventListener("auscula-theme", sync); window.removeEventListener("storage", storage) }
  }, [])
  const toggle = useCallback(() => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark"
    document.documentElement.dataset.theme = next
    try { localStorage.setItem("vl_theme", next) } catch { /* Remains usable in memory. */ }
    window.dispatchEvent(new Event("auscula-theme"))
  }, [])
  return { theme, toggle }
}

/* API connectivity indicator — makes "backend down" visible instead of mysterious. */
import { useEffect as _useEffect, useState as _useState } from "react"

export function useApiStatus(intervalMs = 20000): { online: boolean; checked: boolean } {
  const [online, setOnline] = useState(true)
  const [checked, setChecked] = useState(false)

  _useEffect(() => {
    let stop = false
    async function ping() {
      try {
        const r = await fetch("/api/health", { signal: AbortSignal.timeout(4000) })
        if (!stop) setOnline(r.ok)
      } catch {
        if (!stop) setOnline(false)
      } finally {
        if (!stop) setChecked(true)
      }
    }
    ping()
    const t = setInterval(ping, intervalMs)
    return () => { stop = true; clearInterval(t) }
  }, [intervalMs])

  return { online, checked }
}
