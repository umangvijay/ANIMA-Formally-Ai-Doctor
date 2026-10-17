import { useEffect, useMemo, useRef, useState } from "react"
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom"
import { Icon, Logo, ScrollProgress } from "../../components/ui"
import { auth } from "../../lib/api"
import { useAuth } from "../../lib/hooks"
import { useApiStatus, useTheme } from "../../lib/theme"

type Cmd = { id: string; label: string; hint: string; run: () => void }

function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const nav = useNavigate()
  const { theme, toggle } = useTheme()
  const [q, setQ] = useState("")
  const [idx, setIdx] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)

  const cmds: Cmd[] = useMemo(
    () => [
      { id: "chat", label: "Conversations", hint: "chat with the engine", run: () => nav("/app/chat") },
      { id: "new", label: "New conversation", hint: "start a fresh thread", run: () => nav("/app/chat") },
      { id: "reports", label: "Reports", hint: "upload & analyze", run: () => nav("/app/reports") },
      { id: "status", label: "Status & knowledge", hint: "tiers, index, health", run: () => nav("/app/status") },
      { id: "settings", label: "Settings", hint: "profile & data", run: () => nav("/app/settings") },
      { id: "home", label: "Home", hint: "back to the site", run: () => nav("/") },
      { id: "theme", label: theme === "light" ? "Switch to night" : "Switch to day", hint: "theme", run: toggle },
    ],
    [nav, theme, toggle],
  )

  const filtered = cmds.filter((c) => (c.label + c.hint).toLowerCase().includes(q.trim().toLowerCase()))
  const askCandidate = q.trim().length >= 8
    ? { label: `Ask Auscula: “${q.trim().slice(0, 42)}…”`, hint: "send straight to the engine", run: () => nav(`/app/chat?q=${encodeURIComponent(q.trim())}`) }
    : null
  const options = askCandidate ? [askCandidate, ...filtered] : filtered

  useEffect(() => {
    if (open) {
      setQ("")
      setIdx(0)
      setTimeout(() => inputRef.current?.focus(), 30)
    }
  }, [open])

  if (!open) return null
  return (
    <div
      className="cmdk-overlay"
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
      role="dialog"
      aria-modal="true"
      aria-label="Command palette"
    >
      <div className="cmdk glass-strong">
        <input
          ref={inputRef}
          className="cmdk-input"
          placeholder="Type a command… (chat, reports, theme)"
          value={q}
          onChange={(e) => { setQ(e.target.value); setIdx(0) }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") { e.preventDefault(); setIdx((i) => Math.min(i + 1, options.length - 1)) }
            else if (e.key === "ArrowUp") { e.preventDefault(); setIdx((i) => Math.max(i - 1, 0)) }
            else if (e.key === "Enter" && options[idx]) { options[idx].run(); onClose() }
            else if (e.key === "Escape") onClose()
          }}
        />
        <div className="cmdk-list">
          {options.length === 0 && <div className="small" style={{ padding: "10px 14px" }}>No matching command.</div>}
          {options.map((c, i) => (
            <button
              key={c.label}
              className={`cmdk-item ${i === idx ? "on" : ""}`}
              onMouseEnter={() => setIdx(i)}
              onClick={() => { c.run(); onClose() }}
            >
              <span>{c.label}</span>
              <span className="small">{c.hint}</span>
            </button>
          ))}
        </div>
        <div className="cmdk-foot">
          <span>↑↓ navigate</span><span>↵ run</span><span>esc close</span>
        </div>
      </div>
    </div>
  )
}

export function AppLayout() {
  const { user } = useAuth()
  const nav = useNavigate()
  const location = useLocation()
  const { theme, toggle } = useTheme()
  const { online, checked } = useApiStatus()
  const [paletteOpen, setPaletteOpen] = useState(false)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault()
        setPaletteOpen((o) => !o)
      }
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [])

  async function logout() {
    await auth.logout()
    nav("/")
  }

  return (
    <>
      <header className="nav">
        <div className="wrap-wide nav-inner">
          <NavLink to="/" className="row" style={{ gap: 10, color: "inherit" }}>
            <Logo size={30} />
            <span className="serif" style={{ fontSize: "1.25rem", fontWeight: 620 }}>
              Auscula<span style={{ color: "var(--amber)" }}> Vedastra</span>
            </span>
          </NavLink>
          <div className="nav-cta">
            <button className="chip cmdk-trigger" onClick={() => setPaletteOpen(true)} title="Command palette">
              <Icon name="brain" size={13} /> ⌘K
            </button>
            {checked && (
              <span className={`api-dot ${online ? "" : "off"}`} title={online ? "Connected to the Auscula API" : "API unreachable — answers won't generate"}>
                <span className="dot" /> {online ? "live" : "offline"}
              </span>
            )}
            <span className="badge pine" title={`Signed in as ${user?.email ?? ""}`}>
              {(user?.full_name || user?.email || "").split(" ")[0] || "you"} · {user?.plan === "free" ? "Sprout" : user?.plan}
            </span>
            <button
              className="chip theme-word"
              onClick={toggle}
              aria-label="Toggle dark mode"
              title="Switch theme"
              style={{ display: "inline-flex", alignItems: "center", gap: 7, padding: "8px 13px" }}
            >
              <Icon name={theme === "light" ? "moon" : "sun"} size={13} /> {theme === "light" ? "night" : "day"}
            </button>
            <button className="btn outline small" onClick={logout}>Sign out</button>
          </div>
        </div>
      </header>
      <ScrollProgress />
      <div className="appshell wrap-wide">
        <aside className="appnav">
          <div className="nav-group">
            <div className="nav-label">Care</div>
            <NavLink to="/app/chat" className={({ isActive }) => `item ${isActive ? "active" : ""}`}>
              <Icon name="chat" /> Conversations
            </NavLink>
            <NavLink to="/app/reports" className={({ isActive }) => `item ${isActive ? "active" : ""}`}>
              <Icon name="report" /> Reports
            </NavLink>
          </div>
          <div className="nav-group">
            <div className="nav-label">System</div>
            {user?.role === "admin" && (
              <NavLink to="/app/admin" className={({ isActive }) => `item ${isActive ? "active" : ""}`}>
                <Icon name="shield" /> Admin console
              </NavLink>
            )}
            <NavLink to="/app/status" className={({ isActive }) => `item ${isActive ? "active" : ""}`}>
              <Icon name="status" /> Status &amp; knowledge
            </NavLink>
            <NavLink to="/app/settings" className={({ isActive }) => `item ${isActive ? "active" : ""}`}>
              <Icon name="settings" /> Settings
            </NavLink>
          </div>
          <div className="nav-group">
            <div className="nav-label">Site</div>
            <NavLink to="/" className="item"><Icon name="home" /> Home</NavLink>
          </div>
        </aside>
        <main className="appmain page-fade" key={location.pathname}>
          <Outlet />
        </main>
      </div>
      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </>
  )
}
