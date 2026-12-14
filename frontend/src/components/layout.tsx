import { useEffect, useState } from "react"
import { Link, NavLink, useLocation } from "react-router-dom"
import { useAuth } from "../lib/hooks"

async function apiGet(path: string) {
  const r = await fetch(path, { headers: { Authorization: `Bearer ${localStorage.getItem("vl_at") || ""}` } })
  if (!r.ok) throw new Error(String(r.status))
  return r.json()
}
import { useApiStatus, useTheme } from "../lib/theme"
import { LANGS, t, useLang } from "../lib/i18n"
import { Icon, Logo } from "./ui"

export function SiteNav() {
  const { user } = useAuth()
  const { theme, toggle } = useTheme()
  const { online, checked } = useApiStatus()
  const { lang, set } = useLang()
  const [bellOpen, setBellOpen] = useState(false)
  const [notifications, setNotifications] = useState<{ notifications: any[]; unread: number } | null>(null)
  const [menuOpen, setMenuOpen] = useState(false)
  const [hidden, setHidden] = useState(false)
  const [scrolled, setScrolled] = useState(false)
  const { pathname } = useLocation()
  const home = pathname === "/"

  useEffect(() => {
    setMenuOpen(false)
  }, [pathname])

  useEffect(() => {
    if (!user) return
    const load = () => apiGet("/api/notifications").then(setNotifications).catch(() => {})
    load()
    const t = setInterval(load, 60000)
    return () => clearInterval(t)
  }, [user])

  async function openBell() {
    setBellOpen((o) => !o)
    if (!bellOpen && notifications?.unread) {
      await fetch("/api/notifications/read", { method: "POST", headers: { Authorization: `Bearer ${localStorage.getItem("vl_at") || ""}` } }).catch(() => {})
      setNotifications((n) => (n ? { ...n, unread: 0 } : n))
    }
  }

  // auto-hide on scroll down, reveal on scroll up
  useEffect(() => {
    let lastY = window.scrollY
    const onScroll = () => {
      const y = window.scrollY
      setScrolled(y > 8)
      if (Math.abs(y - lastY) > 8) {
        setHidden(y > lastY && y > 120)
        lastY = y
      }
    }
    onScroll()
    window.addEventListener("scroll", onScroll, { passive: true })
    return () => window.removeEventListener("scroll", onScroll)
  }, [])

  const links = [
    ["/", "Home"],
    ["/features", t("nav.modules")],
    ["/pricing", t("nav.pricing")],
    ["/docs", t("nav.docs")],
    ["/blog", t("nav.blog")],
    ["/faq", t("nav.faq")],
    ["/about", t("nav.about")],
    ["/contact", t("nav.contact")],
  ] as const
  const mobileLinks = [
    ["/", "Home"],
    ["/features", t("nav.modules")],
    ["/pricing", t("nav.pricing")],
    ["/docs", t("nav.docs")],
    ["/blog", t("nav.blog")],
    ["/faq", t("nav.faq")],
    ["/about", t("nav.about")],
    ["/contact", t("nav.contact")],
  ] as const

  return (
    <>
      <header className={`nav ${home ? "room-nav" : ""} ${hidden && !menuOpen ? "hidden-nav" : ""} ${scrolled ? "scrolled" : ""}`}>
        <div className="wrap nav-inner">
          <Link to="/" className="row" style={{ gap: 10, color: "inherit" }}>
            <Logo size={30} />
            <span className="brand-mono">AUSCULA<b>.</b></span>
          </Link>
          <nav className="nav-links" aria-label="Primary">
            {(home ? [["/features", "Chorus"], ["/pricing", "Scores"], ["/app/reports", "Archive"], ["/blog", "Reel"]] : links).map(([to, label]) => (
              <NavLink key={to} to={to} className={({ isActive }) => (isActive ? "active" : "")}>
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="nav-cta">
            {checked && (
              <span className={`api-dot ${online ? "" : "off"}`} title={online ? "Connected to the Auscula API" : "API unreachable — answers won't generate"}>
                <span className="dot" /> {online ? "live" : "offline"}
              </span>
            )}
            {user && (
              <span className="bell">
                <button className="chip" onClick={openBell} aria-label="Notifications" title="Notifications" style={{ padding: "8px 11px" }}>
                  🔔
                </button>
                {!!notifications?.unread && <span className="bell-badge">{notifications.unread}</span>}
                {bellOpen && (
                  <div className="bell-menu">
                    {(notifications?.notifications || []).length === 0 && (
                      <div className="bell-item small">No notifications — all quiet.</div>
                    )}
                    {(notifications?.notifications || []).slice(0, 8).map((n) => (
                      <div key={n.id} className={`bell-item ${n.read ? "" : "unread"}`}>
                        <b>{n.title}</b>
                        <div className="small">{n.body}</div>
                        <div className="small">{new Date(n.created_at).toLocaleString()}</div>
                      </div>
                    ))}
                  </div>
                )}
              </span>
            )}
            <button className="chip theme-word" onClick={toggle} aria-label="Toggle day / night room" title="Theme automatically saved" style={{ display: "inline-flex", alignItems: "center", gap: 7, padding: "8px 13px" }}>
              <Icon name={theme === "light" ? "moon" : "sun"} size={13} /> {theme === "light" ? "Night room" : "Day room"}
            </button>
            <select
              className="chip lang-select"
              value={lang}
              onChange={(e) => set(e.target.value as any)}
              aria-label="Language"
              title="Language"
              style={{ padding: "7px 8px", fontSize: "0.72rem", fontFamily: "var(--mono)" }}
            >
              {LANGS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
            </select>
            {user ? (
              <Link className="btn primary small" to="/app/chat">
                <Icon name="pulse" size={15} /> Open Auscula
              </Link>
            ) : (
              <>
                <Link className="btn ghost small" to="/signin">{t("nav.signin")}</Link>
                <Link className="btn primary small" to="/signup">{t("nav.getStarted")}</Link>
              </>
            )}
            <button className="menu-btn" onClick={() => setMenuOpen(!menuOpen)} aria-label="Toggle menu" aria-expanded={menuOpen}>
              <Icon name={menuOpen ? "close" : "menu"} size={20} />
            </button>
          </div>
        </div>
      </header>
      {menuOpen && (
        <nav className="mobile-menu" aria-label="Mobile">
          {mobileLinks.map(([to, label]) => (
            <NavLink key={to} to={to} className={({ isActive }) => (isActive ? "active" : "")}>
              {label}
            </NavLink>
          ))}
          {user ? (
            <NavLink to="/app/chat" className="btn primary" style={{ marginTop: 10 }}>Open Auscula</NavLink>
          ) : (
            <div className="row" style={{ marginTop: 10 }}>
              <NavLink to="/signin" className="btn outline" style={{ flex: 1 }}>Sign in</NavLink>
              <NavLink to="/signup" className="btn primary" style={{ flex: 1 }}>Create free account</NavLink>
            </div>
          )}
        </nav>
      )}
    </>
  )
}

export function SiteFooter() {
  const { theme, toggle } = useTheme()
  const { online, checked } = useApiStatus(30000)
  return (
    <footer className="site">
      <div className="wrap">
        <div className="foot-grid">
          <div>
            <div className="row" style={{ gap: 10, marginBottom: 14 }}>
              <Logo size={28} />
              <span className="serif" style={{ fontSize: "1.2rem", fontWeight: 620 }}>
                Auscula
              </span>
            </div>
            <p className="small" style={{ maxWidth: "30ch" }}>
              Hear what your body is saying. Real AI, real evidence, three tiers of intelligence — never canned answers.
            </p>
            <div className="row" style={{ gap: 8, marginTop: 10 }}>
              <span className="badge ghost">FastAPI</span>
              <span className="badge ghost">React 19</span>
              <span className="badge ghost">ChromaDB</span>
            </div>
          </div>
          <div>
            <h4>Product</h4>
            <Link to="/features">Features</Link>
            <Link to="/pricing">Pricing</Link>
            <Link to="/docs">API docs</Link>
            <Link to="/app/status">System status</Link>
          </div>
          <div>
            <h4>Company</h4>
            <Link to="/about">About</Link>
            <Link to="/blog">Blog</Link>
            <Link to="/contact">Contact</Link>
            <Link to="/faq">FAQ</Link>
            <Link to="/privacy">Privacy</Link>
            <Link to="/terms">Terms</Link>
          </div>
          <div>
            <h4>Start</h4>
            <Link to="/signup">Create account</Link>
            <Link to="/signin">Sign in</Link>
            <Link to="/app/chat">Symptom chat</Link>
            <Link to="/app/reports">Analyze a report</Link>
          </div>
        </div>
        <div className="disclaimer-note" style={{ marginBottom: 24 }}>
          <b>Medical disclaimer.</b> Auscula is an informational AI system, not a medical device and not a
          substitute for professional medical advice, diagnosis, or treatment. Always consult a qualified
          healthcare provider. In an emergency, contact local emergency services immediately.
        </div>
        <div className="foot-status" role="status">
          <span className={`pulse ${checked && !online ? "down" : ""}`} />
          <span>auscula signal · {checked ? (online ? "all systems nominal" : "api unreachable — degraded") : "probing"}</span>
          <span>· engine tiers: auto-fall</span>
          <span>· guardrails: on</span>
        </div>
        <div className="foot-base">
          <span>© {new Date().getFullYear()} Auscula Health Intelligence · built by Umang Vijay</span>
          <div className="row" style={{ gap: 14 }}>
            <a href="mailto:godumang35@gmail.com">godumang35@gmail.com</a>
            <a href="https://www.linkedin.com/in/umangvijay/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
            <a href="https://github.com/umangvijay" target="_blank" rel="noopener noreferrer">GitHub</a>
            <button onClick={toggle} className="chip" style={{ border: "1px solid var(--hairline-strong)" }} aria-label="Toggle theme">
              <Icon name={theme === "light" ? "moon" : "sun"} size={13} /> {theme}
            </button>
          </div>
        </div>
      </div>
    </footer>
  )
}
