import { lazy, Suspense, useState, useEffect } from "react"
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom"
import { ErrorBoundary } from "./components/ErrorBoundary"
import { BackToTop, ScrollProgress } from "./components/ui"
import { PageChrome } from "./components/PageChrome"
import { SiteFooter, SiteNav } from "./components/layout"
import { useAuth } from "./lib/hooks"
import { renderMarkdown } from "./lib/md"
import { AppLayout } from "./views/app/AppLayout"

/* Route-level code splitting: every page is its own chunk; the 3D theme
   scenes live behind a further lazy boundary so they never touch the
   landing-page bundle unless WebGL is actually available. */
const Chat = lazy(() => import("./views/app/Chat"))
const Reports = lazy(() => import("./views/app/Reports"))
const Status = lazy(() => import("./views/app/Status"))
const Settings = lazy(() => import("./views/app/Settings"))
const Admin = lazy(() => import("./views/app/Admin"))
const Home = lazy(() => import("./views/Home"))
const Features = lazy(() => import("./views/Features"))
const Pricing = lazy(() => import("./views/Pricing"))
const Blog = lazy(() => import("./views/Blog"))
const BlogPost = lazy(() => import("./views/BlogPost"))
const About = lazy(() => import("./views/About"))
const Docs = lazy(() => import("./views/Docs"))
const FAQ = lazy(() => import("./views/FAQ"))
const Contact = lazy(() => import("./views/Contact"))
const Auth = lazy(() => import("./views/Auth"))
const NotFound = lazy(() => import("./views/NotFound"))
const VerifyEmail = lazy(() => import("./views/VerifyEmail"))
const ResetPassword = lazy(() => import("./views/ResetPassword"))
const ShareView = lazy(() => import("./views/ShareView"))

function RouteFallback() {
  return (
    <div style={{ display: "grid", placeItems: "center", minHeight: "40vh" }} aria-busy="true">
      <span className="pulse" />
    </div>
  )
}

function ScrollTop() {
  const { pathname } = useLocation()
  useEffect(() => window.scrollTo(0, 0), [pathname])
  return null
}

function RequireAuth({ children }: { children: React.ReactElement }) {
  const { user, ready } = useAuth()
  if (!ready) return null
  if (!user) return <Navigate to="/signin" replace />
  return children
}

function PublicShell({ children }: { children: React.ReactElement }) {
  const { pathname } = useLocation()
  const bare = pathname === "/" // the living-body experience owns the whole screen
  return (
    <>
      {!bare && <ScrollProgress />}
      <SiteNav />
      <main id="main-content" key={pathname} className={bare ? "world-page" : "page-fade editorial-page"}>{!bare && <PageChrome />}{children}</main>
      {!bare && <SiteFooter />}
      {!bare && <BackToTop />}
    </>
  )
}

export default function App() {
  return (
    <ErrorBoundary>
    <div className="grain-overlay" aria-hidden />
    <BrowserRouter>
      <ScrollTop />
      <Suspense fallback={<RouteFallback />}>
        <Routes>
          {/* public site */}
          <Route path="/" element={<PublicShell><Home /></PublicShell>} />
          <Route path="/features" element={<PublicShell><Features /></PublicShell>} />
          <Route path="/pricing" element={<PublicShell><Pricing /></PublicShell>} />
          <Route path="/blog" element={<PublicShell><Blog /></PublicShell>} />
          <Route path="/blog/:slug" element={<PublicShell><BlogPost /></PublicShell>} />
          <Route path="/about" element={<PublicShell><About /></PublicShell>} />
          <Route path="/docs" element={<PublicShell><Docs /></PublicShell>} />
          <Route path="/faq" element={<PublicShell><FAQ /></PublicShell>} />
          <Route path="/contact" element={<PublicShell><Contact /></PublicShell>} />
          <Route path="/signin" element={<PublicShell><Auth mode="signin" /></PublicShell>} />
          <Route path="/signup" element={<PublicShell><Auth mode="signup" /></PublicShell>} />

          {/* authenticated app */}
          <Route path="/app" element={<RequireAuth><AppLayout /></RequireAuth>}>
            <Route index element={<Navigate to="/app/chat" replace />} />
            <Route path="chat" element={<Chat />} />
            <Route path="reports" element={<Reports />} />
            <Route path="status" element={<Status />} />
            <Route path="settings" element={<Settings />} />
            <Route path="admin" element={<Admin />} />
          </Route>

          {/* auth utility */}
          <Route path="/verify-email" element={<PublicShell><VerifyEmail /></PublicShell>} />
          <Route path="/reset-password" element={<PublicShell><ResetPassword /></PublicShell>} />
          <Route path="/share/:token" element={<PublicShell><ShareView /></PublicShell>} />
          <Route path="/privacy" element={<PublicShell><LegalPage slug="privacy" /></PublicShell>} />
          <Route path="/terms" element={<PublicShell><LegalPage slug="terms" /></PublicShell>} />

          <Route path="*" element={<PublicShell><NotFound /></PublicShell>} />
        </Routes>
      </Suspense>
    </BrowserRouter>
    </ErrorBoundary>
  )
}

function LegalPage({ slug }: { slug: string }) {
  const [body, setBody] = useState("")
  useEffect(() => {
    fetch(`/api/content/${slug}`)
      .then((r) => r.json())
      .then((d) => setBody(d.body_md || "# Not available"))
      .catch(() => setBody("# Not available"))
  }, [slug])
  return (
    <section className="section">
      <div className="wrap" style={{ maxWidth: 780 }}>
        <div className="md" dangerouslySetInnerHTML={{ __html: renderMarkdown(body) }} />
      </div>
    </section>
  )
}
