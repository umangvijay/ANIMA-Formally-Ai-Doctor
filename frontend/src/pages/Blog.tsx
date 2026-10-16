import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { Reveal } from "../components/ui"

type Post = { slug: string; title: string; excerpt: string; tags: string[] }

export default function Blog() {
  const [posts, setPosts] = useState<Post[]>([])
  const [missing, setMissing] = useState(false)

  useEffect(() => {
    fetch("/api/content/blog")
      .then((r) => r.json())
      .then((d) => {
        const meta = d.meta || []
        if (meta.length) setPosts(meta)
        else setMissing(true)
      })
      .catch(() => setMissing(true))
  }, [])

  return (
    <>
      <section className="hero" style={{ paddingBottom: 24 }}>
        <div className="wrap">
          <Reveal><span className="eyebrow">The Auscula Journal</span></Reveal>
          <Reveal delay={80}><h1>How the lens <em className="accent">actually works</em></h1></Reveal>
          <Reveal delay={140}>
            <p className="lead mt-2" style={{ maxWidth: "52ch" }}>
              Engineering and product notes — no hype, just how the system thinks.
            </p>
          </Reveal>
        </div>
      </section>
      <section className="section tight">
        <div className="wrap">
          {missing && (
            <p className="muted">The journal is warming up — posts are served dynamically from the content API and will appear here.</p>
          )}
          <div className="stack">
            {posts.map((p, i) => (
              <Reveal key={p.slug} delay={Math.min(i * 90, 360)}>
                <Link to={`/blog/${p.slug}`} className="card hoverable glass" style={{ color: "inherit", textDecoration: "none", display: "block" }}>
                  <div className="spread">
                    <div style={{ maxWidth: "60ch" }}>
                      <div className="row small" style={{ gap: 8, marginBottom: 8 }}>
                        {p.tags?.map((t) => <span key={t} className="badge amber">{t}</span>)}
                        <span className="serif" style={{ color: "var(--ink-faint)", fontStyle: "italic" }}>No. {String(posts.length - i).padStart(2, "0")}</span>
                      </div>
                      <h2 style={{ fontSize: "1.6rem", margin: "0 0 8px" }}>{p.title}</h2>
                      <p className="muted" style={{ margin: 0 }}>{p.excerpt}</p>
                    </div>
                    <span className="serif" style={{ fontSize: "1.8rem", color: "var(--amber)" }} aria-hidden>→</span>
                  </div>
                </Link>
              </Reveal>
            ))}
          </div>
        </div>
      </section>
    </>
  )
}
