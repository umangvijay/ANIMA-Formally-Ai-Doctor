/* Minimal, safe markdown block parser shared by About / Blog / Docs.
   Escapes HTML first; supports headings, bold/italic, inline code, fenced
   code blocks, lists (with continuation lines), tables and paragraphs. */

function esc(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
}

function inline(s: string): string {
  return s
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])\*([^*\n]+)\*(?=[\s).,!?]|$)/g, "$1<em>$2</em>")
    .replace(/(^|[\s(])_([^_\n]+)_(?=[\s).,!?]|$)/g, "$1<em>$2</em>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
}

export function renderMarkdown(src: string, opts: { stripFirstH1?: boolean } = {}): string {
  const lines = src.replace(/\r\n?/g, "\n").split("\n")
  const out: string[] = []
  let i = 0
  let sawH1 = false

  while (i < lines.length) {
    const line = lines[i]

    // fenced code
    if (/^\s*```/.test(line)) {
      const body: string[] = []
      i += 1
      while (i < lines.length && !/^\s*```/.test(lines[i])) {
        body.push(lines[i])
        i += 1
      }
      i += 1 // closing fence
      out.push(`<pre><code>${esc(body.join("\n").replace(/^\w*\n/, "").trim())}</code></pre>`)
      continue
    }

    // heading
    const h = /^(#{1,4})\s+(.*)$/.exec(line)
    if (h) {
      const level = h[1].length
      if (level === 1 && opts.stripFirstH1 && !sawH1) {
        sawH1 = true
        i += 1
        continue
      }
      out.push(`<h${level}>${inline(esc(h[2]))}</h${level}>`)
      i += 1
      continue
    }

    // table
    if (/^\s*\|.*\|\s*$/.test(line)) {
      const rows: string[] = []
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) {
        rows.push(lines[i])
        i += 1
      }
      const cells = rows
        .filter((r) => !/^\s*\|[\s:|-]+\|\s*$/.test(r))
        .map((r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim()))
      if (cells.length) {
        const [head, ...body] = cells
        out.push(
          `<table><thead><tr>${head.map((c) => `<th>${inline(esc(c))}</th>`).join("")}</tr></thead>` +
          `<tbody>${body.map((r) => `<tr>${r.map((c) => `<td>${inline(esc(c))}</td>`).join("")}</tr>`).join("")}</tbody></table>`,
        )
      }
      continue
    }

    // list (with continuation lines)
    if (/^\s*[-*]\s+/.test(line)) {
      const items: string[] = []
      while (i < lines.length) {
        const m = /^\s*[-*]\s+(.*)$/.exec(lines[i])
        if (m) {
          items.push(m[1])
          i += 1
          // absorb continuation lines (indented or plain non-empty, non-special)
          while (
            i < lines.length &&
            lines[i].trim() !== "" &&
            !/^\s*([-*]\s+|#{1,4}\s+|\|)/.test(lines[i]) &&
            !/^\s*```/.test(lines[i])
          ) {
            items[items.length - 1] += " " + lines[i].trim()
            i += 1
          }
        } else if (lines[i].trim() !== "" && items.length) {
          items[items.length - 1] += " " + lines[i].trim()
          i += 1
        } else {
          break
        }
      }
      out.push(`<ul>${items.map((it) => `<li>${inline(esc(it))}</li>`).join("")}</ul>`)
      continue
    }

    // blank line
    if (line.trim() === "") {
      i += 1
      continue
    }

    // paragraph: consecutive plain lines
    const para: string[] = []
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !/^\s*([-*]\s+|#{1,4}\s+|\||```)/.test(lines[i])
    ) {
      para.push(lines[i].trim())
      i += 1
    }
    if (para.length) out.push(`<p>${inline(esc(para.join(" ")))}</p>`)
  }

  return out.join("\n")
}
