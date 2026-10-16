import { useEffect, useState } from "react"
import { Link, useParams } from "react-router-dom"
import { Reveal } from "../components/ui"
import { renderMarkdown } from "../lib/md"

type Post = { slug: string; title: string; excerpt: string; body_md: string; tags: string[] }

export default function BlogPost() {
  const { slug } = useParams()
  const [post, setPost] = useState<Post | null>(null)
  const [missing, setMissing] = useState(false)

  useEffect(() => {
    fetch("/api/content/blog")
      .then((r) => r.json())
      .then((d) => {
        const found: Post | undefined = (d.meta || []).find((p: Post) => p.slug === slug)
        if (found) setPost(found)
        else setMissing(true)
      })
      .catch(() => setMissing(true))
  }, [slug])

  if (missing) {
    return (
      <section className="section">
        <div className="wrap center">
          <Reveal>
            <div>
              <h2>Post not found</h2>
              <Link to="/blog" className="btn outline mt-2">← Back to the journal</Link>
            </div>
          </Reveal>
        </div>
      </section>
    )
  }

  return (
    <section className="section">
      <div className="wrap" style={{ maxWidth: 780 }}>
        <Link to="/blog" className="small">← All posts</Link>
        {post && (
          <Reveal>
            <article>
              <div className="row small mt-2" style={{ gap: 8 }}>
                {post.tags?.map((t) => <span key={t} className="badge amber">{t}</span>)}
              </div>
              <h1 style={{ fontSize: "clamp(1.9rem, 4vw, 2.9rem)", margin: "14px 0 10px" }}>{post.title}</h1>
              <p className="lead">{post.excerpt}</p>
              <hr className="dotrule" />
              <div className="md" dangerouslySetInnerHTML={{ __html: renderMarkdown(post.body_md) }} />
            </article>
          </Reveal>
        )}
      </div>
    </section>
  )
}
