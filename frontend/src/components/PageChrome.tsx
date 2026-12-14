import { Link, useLocation } from "react-router-dom"
const labels: Record<string, string> = { features: "Capabilities", pricing: "Membership", about: "Our story", blog: "Journal", docs: "Documentation", faq: "Help centre", contact: "Contact", signin: "Welcome back", signup: "Create your account", privacy: "Privacy", terms: "Terms" }
export function PageChrome() {
  const { pathname } = useLocation()
  const section = pathname.split("/")[1]
  return <div className="page-chrome wrap"><div><Link to="/">AUSCULA</Link><span>/</span><span>{labels[section] || "Workspace"}</span></div><svg viewBox="0 0 150 24" aria-hidden><path d="M0 12H28L35 8L42 16L48 12H63L68 3L74 22L80 8L86 12H150" /></svg><span className="page-chrome-note">HEAR. UNDERSTAND. CONNECT.</span></div>
}
