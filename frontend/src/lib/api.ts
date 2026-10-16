/* Auscula API client — tokens, refresh rotation, SSE streaming. */

const BASE = ""

export type TokenPair = { access_token: string; refresh_token: string; user: User }
export type User = { id: string; email: string; full_name: string; plan: string; role: string }

let accessToken: string | null = localStorage.getItem("vl_at")
let refreshToken: string | null = localStorage.getItem("vl_rt")
let currentUser: User | null = JSON.parse(localStorage.getItem("vl_user") || "null")

type Listener = (u: User | null) => void
const listeners = new Set<Listener>()

export function getUser() { return currentUser }
export function onAuthChange(fn: Listener) {
  listeners.add(fn)
  return () => { listeners.delete(fn) }
}

function setAuth(pair: TokenPair | null) {
  if (pair) {
    accessToken = pair.access_token
    refreshToken = pair.refresh_token
    currentUser = pair.user
    localStorage.setItem("vl_at", pair.access_token)
    localStorage.setItem("vl_rt", pair.refresh_token)
    localStorage.setItem("vl_user", JSON.stringify(pair.user))
  } else {
    accessToken = refreshToken = currentUser = null
    localStorage.removeItem("vl_at")
    localStorage.removeItem("vl_rt")
    localStorage.removeItem("vl_user")
  }
  listeners.forEach((fn) => fn(currentUser))
}

export async function api<T>(path: string, options: RequestInit = {}, retry = true): Promise<T> {
  const headers: Record<string, string> = {
    ...((options.headers as Record<string, string>) || {}),
  }
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json"
  }
  const resp = await fetch(BASE + path, { ...options, headers })
  if (resp.status === 401 && retry && refreshToken) {
    const ok = await tryRefresh()
    if (ok) return api<T>(path, options, false)
    setAuth(null)
  }
  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`
    try {
      const body = await resp.json()
      detail = body?.error?.message || body?.detail || detail
    } catch { /* keep default */ }
    throw new Error(detail)
  }
  return resp.json() as Promise<T>
}

async function tryRefresh(): Promise<boolean> {
  if (!refreshToken) return false
  try {
    const resp = await fetch(BASE + "/api/auth/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    })
    if (!resp.ok) return false
    setAuth((await resp.json()) as TokenPair)
    return true
  } catch {
    return false
  }
}

export const auth = {
  async signup(email: string, password: string, fullName: string) {
    const pair = await api<TokenPair>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name: fullName }),
    })
    setAuth(pair)
    return pair
  },
  async login(email: string, password: string) {
    const pair = await api<TokenPair>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    })
    setAuth(pair)
    return pair
  },
  async logout() {
    try { await api("/api/auth/logout", { method: "POST" }) } catch { /* ignore */ }
    setAuth(null)
  },
}

/* ---------------- chat SSE ---------------- */
export type StreamHandlers = {
  onStatus: (stage: string) => void
  onDelta: (text: string) => void
  onFinal: (payload: any) => void
  onError: (message: string) => void
}

export async function streamChat(
  body: { message: string; thread_id: string | null; profile?: object },
  h: StreamHandlers,
  signal?: AbortSignal,
) {
  if (!accessToken) { h.onError("Sign in to chat"); return }
  const stages: Record<string, string> = {
    safety_check: "Checking safety",
    retrieving_knowledge: "Searching the medical index",
    gathering_live_evidence: "Pulling live WHO · CDC · FDA evidence",
    generating: "Generating your answer",
  }
  try {
    const resp = await fetch(BASE + "/api/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
      body: JSON.stringify(body),
      signal,
    })
    if (!resp.ok || !resp.body) {
      const text = await resp.text().catch(() => "")
      h.onError(text || `Stream failed (${resp.status})`)
      return
    }
    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buf = ""
    for (;;) {
      const { done, value } = await reader.read()
      if (done) break
      buf += decoder.decode(value, { stream: true })
      const parts = buf.split("\n\n")
      buf = parts.pop() || ""
      for (const part of parts) {
        const line = part.trim()
        if (!line.startsWith("data:")) continue
        let evt: any
        try { evt = JSON.parse(line.slice(5).trim()) } catch { continue }
        if (evt.type === "status") h.onStatus(stages[evt.stage] || evt.stage)
        else if (evt.type === "delta") h.onDelta(evt.text)
        else if (evt.type === "final") { h.onFinal(evt); return }
        else if (evt.type === "error") { h.onError(evt.message); return }
      }
    }
  } catch (e: any) {
    if (e?.name === "AbortError") return // stopped by the user — caller keeps the partial text
    h.onError(e?.message || "Stream failed")
  }
}
