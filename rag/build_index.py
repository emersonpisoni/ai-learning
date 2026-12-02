"""Etapa 1 do RAG (offline): ler documentos -> dividir em chunks -> gerar embeddings -> salvar."""
import time

import config
from chunking import chunk_by_paragraphs, chunk_fixed
from ollama_client import embed
from vector_index import VectorIndex


def main():
    chunks = []
    for path in sorted(config.DOCUMENTS_DIR.glob("*.md")):
        text = path.read_text()
        if config.CHUNKING_STRATEGY == "fixed":
            pieces = chunk_fixed(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP)
        else:
            pieces = chunk_by_paragraphs(text, config.CHUNK_SIZE)
        chunks += [{"document": path.name, "text": p} for p in pieces]
        print(f"  {path.name}: {len(pieces)} chunks")

    print(f"\nGerando embeddings de {len(chunks)} chunks com '{config.EMBEDDING_MODEL}'...")
    start = time.time()
    vectors = embed([c["text"] for c in chunks])
    print(f"Pronto em {time.time() - start:.1f}s. Cada chunk virou um vetor de {vectors.shape[1]} dimensões.")

    VectorIndex(chunks, vectors).save()
    print(f"Índice salvo em {config.INDEX_DIR}/")


if __name__ == "__main__":
    main()
