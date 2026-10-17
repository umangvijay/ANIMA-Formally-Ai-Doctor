/* Dark/light theme: applies data-theme to <html>, persists, respects OS. */
import { useCallback, useEffect, useState } from "react"

export type Theme = "light" | "dark"

function initial(): Theme {
  const saved = localStorage.getItem("vl_theme")
  if (saved === "light" || saved === "dark") return saved
  if (window.matchMedia?.("(prefers-color-scheme: dark)").matches) return "dark"
  // seasonal ambience: default to the garden's night mode after dark
  const hour = new Date().getHours()
  return hour >= 19 || hour < 7 ? "dark" : "light"
}

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(initial)

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme)
    localStorage.setItem("vl_theme", theme)
  }, [theme])

  const toggle = useCallback(() => setTheme((t) => (t === "light" ? "dark" : "light")), [])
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
