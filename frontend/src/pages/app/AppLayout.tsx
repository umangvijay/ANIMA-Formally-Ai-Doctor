import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom"
import { Icon, Logo, ScrollProgress } from "../../components/ui"
import { auth } from "../../lib/api"
import { useAuth } from "../../lib/hooks"
import { useApiStatus, useTheme } from "../../lib/theme"

export function AppLayout() {
  const { user } = useAuth()
  const nav = useNavigate()
  const location = useLocation()
  const { theme, toggle } = useTheme()
  const { online, checked } = useApiStatus()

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
    </>
  )
}
