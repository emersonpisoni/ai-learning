"""Configurações do Padel Coach. Mude aqui para fazer experimentos."""
from pathlib import Path

ROOT = Path(__file__).parent
CATALOG_PATH = ROOT / "data" / "rackets.json"
GUIDE_DIR = ROOT / "data" / "guide"
INDEX_DIR = ROOT / "data" / "index"

# Modelo do agente e esforço de raciocínio (low | medium | high | xhigh | max).
MODEL = "claude-opus-5-5"
EFFORT = "medium"

# Preço em US$ por 1M tokens (entrada, saída), para mostrar o custo de cada conversa.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}

# Se o modelo recusar por segurança, a API tenta de novo em outro modelo na mesma chamada.
# Só Opus e Sonnet aceitam. Nas avaliações vamos desligar, para medir só o modelo escolhido.
USE_FALLBACKS = True
MODELS_WITH_FALLBACK = {"claude-opus-5-5", "claude-sonnet-5-5"}

# Limite de rodadas de ferramenta por mensagem do jogador: um freio contra loops infinitos.
MAX_STEPS = 8

# Guardrail em código: se True, a busca no catálogo SEMPRE aplica as restrições obrigatórias do
# perfil (lesão, nível, força), mesmo que o modelo esqueça de pedir. Na fase de avaliação vamos
# comparar o agente com e sem esse guardrail.
ENFORCE_PROFILE_CONSTRAINTS = True

# RAG do guia técnico (embeddings locais pelo Ollama, como no projeto rag/).
OLLAMA_URL = "http://localhost:11434"
EMBEDDING_MODEL = "bge-m3"
GUIDE_TOP_K = 3
