"""ChromaDB vector store wrapper."""
from __future__ import annotations

import threading
from pathlib import Path

import chromadb

from app.core.config import get_settings
from app.core.logging import logger
from app.services.rag.embeddings import embeddings

_collection = None
_lock = threading.Lock()


def _backend_name() -> str:
    return embeddings.active_backend.replace("-", "_") + "_" + embeddings.model_name.replace("/", "_").replace("-", "_")


def get_collection(create: bool = True):
    global _collection
    if _collection is not None:
        return _collection
    with _lock:
        if _collection is not None:
            return _collection
        s = get_settings()
        client = chromadb.PersistentClient(path=str(Path(s.data_dir) / "chroma"))
        name = f"vitalens_{_backend_name()}"[:63]
        try:
            _collection = client.get_collection(name)
        except Exception:
            if not create:
                raise
            _collection = client.create_collection(name, metadata={"hnsw:space": "cosine"})
        return _collection


def reset_collection() -> int:
    """Drop and recreate (used by self-heal). Returns previous count."""
    global _collection
    s = get_settings()
    client = chromadb.PersistentClient(path=str(Path(s.data_dir) / "chroma"))
    name = f"vitalens_{_backend_name()}"[:63]
    try:
        col = client.get_collection(name)
        n = col.count()
        client.delete_collection(name)
        logger.info("vector collection dropped (%s docs)", n)
    except Exception:
        n = 0
    _collection = None
    get_collection()
    return n


def upsert_chunks(items: list[dict]) -> None:
    """items: [{id, text, metadata}]"""
    if not items:
        return
    col = get_collection()
    ids = [i["id"] for i in items]
    docs = [i["text"] for i in items]
    metas = [i["metadata"] for i in items]
    vecs = embeddings.embed(docs)
    col.upsert(ids=ids, documents=docs, metadatas=metas, embeddings=vecs.tolist())


def query(text: str, k: int = 8, where: dict | None = None) -> list[dict]:
    col = get_collection()
    if col.count() == 0:
        return []
    vec = embeddings.embed_one(text).tolist()
    kwargs: dict = {
        "query_embeddings": [vec],
        "n_results": min(k, col.count()),
        "include": ["documents", "metadatas", "distances"],
    }
    if where:
        kwargs["where"] = where
    res = col.query(**kwargs)
    out = []
    for i in range(len(res["ids"][0])):
        out.append(
            {
                "id": res["ids"][0][i],
                "text": res["documents"][0][i],
                "metadata": res["metadatas"][0][i] or {},
                "distance": res["distances"][0][i],
            }
        )
    return out


def count() -> int:
    try:
        return get_collection().count()
    except Exception:
        return 0
