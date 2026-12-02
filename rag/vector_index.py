"""Um "banco vetorial" mínimo: uma matriz numpy + uma lista de metadados.
Bancos como Chroma, pgvector ou Qdrant fazem a mesma coisa, só que com índices
aproximados (ANN) para escalar a milhões de vetores."""
import json
from dataclasses import dataclass

import numpy as np

import config
from ollama_client import embed


@dataclass
class SearchResult:
    document: str
    text: str
    similarity: float


def normalize(vectors: np.ndarray) -> np.ndarray:
    """Divide cada vetor pelo seu tamanho. Depois disso, produto escalar = similaridade de cosseno."""
    norms = np.linalg.norm(vectors, axis=-1, keepdims=True)
    return vectors / np.clip(norms, 1e-12, None)


class VectorIndex:
    def __init__(self, chunks: list[dict], vectors: np.ndarray):
        self.chunks = chunks            # [{"document": ..., "text": ...}, ...]
        self.vectors = normalize(vectors)

    def search(self, question: str, k: int | None = None) -> list[SearchResult]:
        k = k or config.TOP_K
        question_vector = normalize(embed([question])[0])
        similarities = self.vectors @ question_vector   # cosseno com TODOS os chunks de uma vez
        best = np.argsort(-similarities)[:k]
        return [
            SearchResult(
                document=self.chunks[i]["document"],
                text=self.chunks[i]["text"],
                similarity=float(similarities[i]),
            )
            for i in best
        ]

    def save(self):
        config.INDEX_DIR.mkdir(exist_ok=True)
        np.save(config.INDEX_DIR / "vectors.npy", self.vectors)
        (config.INDEX_DIR / "chunks.json").write_text(
            json.dumps(self.chunks, ensure_ascii=False, indent=2)
        )

    @classmethod
    def load(cls) -> "VectorIndex":
        chunks_file = config.INDEX_DIR / "chunks.json"
        if not chunks_file.exists():
            raise SystemExit("Índice não encontrado. Rode primeiro: uv run build_index.py")
        chunks = json.loads(chunks_file.read_text())
        vectors = np.load(config.INDEX_DIR / "vectors.npy")
        return cls(chunks, vectors)
