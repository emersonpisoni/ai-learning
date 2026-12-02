"""Configurações do RAG. Mude aqui para fazer experimentos."""
from pathlib import Path

ROOT = Path(__file__).parent
DOCUMENTS_DIR = ROOT / "documents"
INDEX_DIR = ROOT / "index"

OLLAMA_URL = "http://localhost:11434"

# Modelo que transforma texto em vetor (embedding). bge-m3 é multilíngue e vai bem em português.
EMBEDDING_MODEL = "bge-m3"

# Modelo que gera a resposta final.
LLM_MODEL = "qwen3:8b"

# Chunking: "paragraphs" (respeita a estrutura do markdown) ou "fixed" (janela de caracteres).
CHUNKING_STRATEGY = "paragraphs"
CHUNK_SIZE = 500        # máximo de caracteres por chunk
CHUNK_OVERLAP = 100     # caracteres repetidos entre chunks vizinhos (só na estratégia "fixed")

# Quantos chunks recuperar para cada pergunta.
TOP_K = 4
