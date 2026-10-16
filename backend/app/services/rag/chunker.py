"""Structure-aware chunking tuned for medical text."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class Chunk:
    text: str
    index: int
    title: str = ""
    section: str = ""  # leading markdown heading, e.g. "Sore throat"


TARGET = 900
OVERLAP = 120


def chunk_text(text: str, title: str = "") -> list[Chunk]:
    """Structure-aware chunking for medical text.

    Every markdown heading starts a NEW chunk — a condition must be retrievable
    on its own ("## Sore throat" must never be diluted inside a chunk that leads
    with "## Cough"). Plain paragraphs still pack up to TARGET chars; oversized
    sections slide forward with OVERLAP.
    """
    text = re.sub(r"\r\n?", "\n", text).strip()
    if not text:
        return []
    sections = re.split(r"\n(?=#{1,4}\s)|\n{2,}", text)
    chunks: list[Chunk] = []
    buf = ""
    section = ""

    def flush():
        nonlocal buf
        buf = buf.strip()
        if len(buf) >= 60:
            chunks.append(Chunk(text=buf, index=len(chunks), title=title, section=section))
        buf = ""

    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        if re.match(r"#{1,4}\s", sec):
            flush()  # a heading never shares a chunk with the previous section
            section = _heading_text(sec)
        # oversized sections slide forward in whole sentences — never cut a
        # word in half (a mid-word cut produces garbage like "nchitis: …")
        while len(sec) > TARGET * 1.6:
            flush()
            cut = _sentence_cut(sec, TARGET)
            chunks.append(Chunk(text=sec[:cut], index=len(chunks), title=title, section=section))
            sec = sec[max(cut - OVERLAP, 0):]
        if len(buf) + len(sec) + 2 <= TARGET:
            buf = f"{buf}\n\n{sec}".strip()
        else:
            flush()
            buf = sec
    flush()
    return chunks


def _sentence_cut(text: str, limit: int) -> int:
    """Last paragraph or sentence boundary at or before `limit` (fallback: last space)."""
    cut = text.rfind("\n", 0, limit)
    if cut > limit // 2:
        return cut
    for m in re.finditer(r"[.!?] ", text[:limit]):
        cut = m.end()
    if cut > limit // 2:
        return cut
    space = text.rfind(" ", 0, limit)
    return space if space > limit // 2 else limit


def _heading_text(sec: str) -> str:
    m = re.match(r"#{1,4}\s+(.+)", sec)
    return m.group(1).strip()[:120] if m else ""


def chunk_qa(question: str, answer: str, meta_prefix: str) -> list[Chunk]:
    """One question/answer pair per chunk (exam datasets, FAQs)."""
    text = f"Q: {question}\nA: {answer}"
    if len(text) > TARGET * 2:
        text = text[: TARGET * 2]
    return [Chunk(text=text, index=0, title=meta_prefix)]


def chunk_rows(rows: list[str], source_title: str, per_chunk: int = 12) -> list[Chunk]:
    """Pack short structured rows (e.g., drug vocabulary) into grouped chunks."""
    chunks = []
    for i in range(0, len(rows), per_chunk):
        chunks.append(
            Chunk(text="\n".join(rows[i : i + per_chunk]), index=i // per_chunk, title=source_title)
        )
    return chunks
