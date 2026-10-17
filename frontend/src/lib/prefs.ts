/* Personalization: accent color, motion intensity, density, font size.
   Applied to <html> as data attributes on load; Settings edits them. */
export type Prefs = { accent: "teal" | "amber" | "rose"; motion: "full" | "subtle" | "off"; density: "comfortable" | "compact"; fontSize: number }

const KEY = "vl_prefs"
export const DEFAULTS: Prefs = { accent: "teal", motion: "full", density: "comfortable", fontSize: 100 }

export function getPrefs(): Prefs {
  try {
    return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) || "{}") }
  } catch {
    return { ...DEFAULTS }
  }
}

export function setPrefs(p: Prefs) {
  localStorage.setItem(KEY, JSON.stringify(p))
  apply(p)
  window.dispatchEvent(new CustomEvent("vl-prefs-change", { detail: p }))
}

export function apply(p: Prefs) {
  const el = document.documentElement
  el.dataset.accent = p.accent
  el.dataset.motion = p.motion
  el.dataset.density = p.density
  el.style.fontSize = `${p.fontSize}%`
}

apply(getPrefs())
