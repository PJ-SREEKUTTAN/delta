"""Retrieval-Augmented Generation over approved college documents.

Index file: knowledge/processed/index.json (rebuilt automatically when a document
changes). With a Gemini key, chunks get embeddings and search is semantic. Without
one, search falls back to keyword matching.

Rebuild by hand:  python -m backend.rag
"""
import json
import logging
import math
import re
from pathlib import Path
from typing import Dict, List, Optional

from backend import document_processor as dp
from backend.config import ROOT_DIR, settings

log = logging.getLogger("delta.rag")

DOCS_DIR = ROOT_DIR / "knowledge" / "college_documents"
PROCESSED_FILE = ROOT_DIR / "knowledge" / "processed" / "index.json"
META_FILE = ROOT_DIR / "knowledge" / "metadata" / "sources.json"
EMBED_DIMS = 768

_STOP = {
    "the", "a", "an", "is", "are", "was", "were", "of", "in", "on", "at", "to", "for", "and", "or", "what", "which",
    "who", "how", "do", "does", "can", "i", "me", "my", "you", "it", "this", "that", "with", "about", "tell", "please",
}

_index: Optional[dict] = None


# ---------- helpers ----------
def _tokens(text: str) -> set:
    return {t for t in re.findall(r"\w+", text.lower()) if len(t) > 1 and t not in _STOP}


def _normalize(vec: List[float]) -> List[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _meta() -> Dict[str, dict]:
    try:
        return json.loads(META_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _scan() -> Dict[str, str]:
    if not DOCS_DIR.exists():
        return {}
    return {
        p.name: dp.file_hash(p)
        for p in sorted(DOCS_DIR.iterdir())
        if p.is_file() and p.suffix.lower() in dp.SUPPORTED
    }


# ---------- embeddings ----------
def _embed_documents(texts: List[str]) -> List[List[float]]:
    from google.genai import types

    from backend.services.gemini_service import get_client

    client = get_client()
    vectors: List[List[float]] = []
    for i in range(0, len(texts), 50):
        result = client.models.embed_content(
            model=settings.embedding_model,
            contents=texts[i:i + 50],
            config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT", output_dimensionality=EMBED_DIMS),
        )
        vectors.extend(_normalize(list(e.values)) for e in result.embeddings)
    return vectors


async def _embed_query(text: str) -> List[float]:
    from google.genai import types

    from backend.services.gemini_service import get_client

    result = await get_client().aio.models.embed_content(
        model=settings.embedding_model,
        contents=[text],
        config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY", output_dimensionality=EMBED_DIMS),
    )
    return _normalize(list(result.embeddings[0].values))


# ---------- indexing ----------
def build_index(embed: bool) -> dict:
    meta = _meta()
    chunks: List[dict] = []
    for name in _scan():
        path = DOCS_DIR / name
        try:
            text = dp.clean_text(dp.extract_text(path))
        except Exception as exc:
            log.warning("Skipping %s: %s", name, exc)
            continue
        info = meta.get(name, {})
        for n, piece in enumerate(dp.chunk_text(text)):
            chunks.append({
                "id": f"{name}#{n}",
                "file": name,
                "title": info.get("title", name),
                "url": info.get("url", ""),
                "text": piece,
            })

    embedded = False
    if embed and chunks:
        try:
            vectors = _embed_documents([c["text"] for c in chunks])
            for c, v in zip(chunks, vectors):
                c["embedding"] = v
            embedded = True
        except Exception:
            log.exception("Embedding failed; the index will use keyword search")

    index = {
        "files": _scan(),
        "embedded": embedded,
        "embedding_model": settings.embedding_model if embedded else None,
        "chunks": chunks,
    }
    PROCESSED_FILE.parent.mkdir(parents=True, exist_ok=True)
    PROCESSED_FILE.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    log.info("Knowledge index built: %d chunks, semantic=%s", len(chunks), embedded)
    return index


def ensure_index() -> dict:
    """Load the saved index, rebuilding it if documents or embedding settings changed."""
    global _index
    have_key = bool(settings.gemini_api_key)
    saved = None
    try:
        saved = json.loads(PROCESSED_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass

    stale = (
        saved is None
        or saved.get("files") != _scan()
        or (have_key and not saved.get("embedded"))
        or (saved.get("embedded") and saved.get("embedding_model") != settings.embedding_model)
    )
    _index = build_index(embed=have_key) if stale else saved
    return _index


def status() -> dict:
    idx = _index or {}
    return {"chunks": len(idx.get("chunks", [])), "semantic": bool(idx.get("embedded"))}


# ---------- retrieval ----------
def keyword_search(index: dict, query: str, k: int) -> List[dict]:
    q = _tokens(query)
    if not q:
        return []
    scored = []
    for c in index.get("chunks", []):
        overlap = len(q & _tokens(c["text"] + " " + c["title"]))
        if overlap:
            scored.append((overlap / len(q), c))
    scored.sort(key=lambda s: s[0], reverse=True)
    return [{**c, "score": round(s, 3)} for s, c in scored[:k]]


async def retrieve(query: str, k: Optional[int] = None) -> List[dict]:
    k = k or settings.rag_top_k
    index = _index if _index is not None else ensure_index()
    if not index.get("chunks"):
        return []

    if index.get("embedded") and settings.gemini_api_key:
        try:
            qv = await _embed_query(query)
            scored = [(sum(a * b for a, b in zip(qv, c["embedding"])), c) for c in index["chunks"]]
            scored.sort(key=lambda s: s[0], reverse=True)
            hits = [{**c, "score": round(s, 3)} for s, c in scored[:k] if s >= settings.rag_min_score]
            if hits:
                return [{k2: v for k2, v in h.items() if k2 != "embedding"} for h in hits]
            return []
        except Exception:
            log.exception("Semantic search failed; using keyword search")

    return [{k2: v for k2, v in h.items() if k2 != "embedding"} for h in keyword_search(index, query, k)]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = build_index(embed=bool(settings.gemini_api_key))
    print(f"Indexed {len(result['chunks'])} chunks from {len(result['files'])} files. Semantic search: {result['embedded']}")
