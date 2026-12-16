"""RAG do guia técnico: divide os textos por seção, gera embeddings no Ollama e busca por similaridade.

É a mesma ideia do projeto rag/, em versão compacta: chunk por seção (## título) com o nome do
arquivo e da seção na frente do texto, vetores normalizados e produto escalar para a similaridade.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import requests

import config


def chunk_guide() -> list[dict]:
    """Um chunk por seção '## ' de cada arquivo, com um cabeçalho 'Documento > Seção'."""
    chunks = []
    for path in sorted(config.GUIDE_DIR.glob("*.md")):
        lines = path.read_text().splitlines()
        title = lines[0].lstrip("# ").strip()
        section, buffer = "Introdução", []

        def flush():
            text = "\n".join(buffer).strip()
            if text:
                chunks.append({"source": path.name, "section": section,
                               "text": f"{title} > {section}\n{text}"})

        for line in lines[1:]:
            if line.startswith("## "):
                flush()
                section, buffer = line[3:].strip(), []
            else:
                buffer.append(line)
        flush()
    return chunks


def embed(texts: list[str]) -> np.ndarray:
    response = requests.post(f"{config.OLLAMA_URL}/api/embed",
                             json={"model": config.EMBEDDING_MODEL, "input": texts}, timeout=300)
    response.raise_for_status()
    vectors = np.array(response.json()["embeddings"], dtype=np.float32)
    return vectors / np.clip(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12, None)


def build_index() -> None:
    chunks = chunk_guide()
    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    np.save(config.INDEX_DIR / "vectors.npy", embed([c["text"] for c in chunks]))
    (config.INDEX_DIR / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False, indent=2))
    # stderr, não stdout: no servidor MCP o stdout é o canal do protocolo.
    print(f"Índice do guia: {len(chunks)} trechos", file=sys.stderr)


_index = None


def search(query: str, k: int = config.GUIDE_TOP_K) -> list[dict]:
    global _index
    if _index is None:
        if not (config.INDEX_DIR / "vectors.npy").exists():
            build_index()
        _index = (np.load(config.INDEX_DIR / "vectors.npy"),
                  json.loads((config.INDEX_DIR / "chunks.json").read_text()))
    vectors, chunks = _index
    similarities = vectors @ embed([query])[0]
    best = np.argsort(-similarities)[:k]
    return [{**chunks[i], "score": round(float(similarities[i]), 3)} for i in best]


if __name__ == "__main__":
    build_index()
