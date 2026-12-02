"""Chamadas HTTP ao Ollama. Sem SDK de propósito: assim você vê exatamente o que é enviado."""
import numpy as np
import requests

import config


def embed(texts: list[str]) -> np.ndarray:
    """Transforma uma lista de textos em uma matriz (n_textos x dimensões)."""
    response = requests.post(
        f"{config.OLLAMA_URL}/api/embed",
        json={"model": config.EMBEDDING_MODEL, "input": texts},
        timeout=300,
    )
    response.raise_for_status()
    return np.array(response.json()["embeddings"], dtype=np.float32)


def generate(message: str, system: str = "") -> str:
    """Pede uma resposta ao LLM (sem streaming, temperatura 0 para ser reprodutível)."""
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": message})

    response = requests.post(
        f"{config.OLLAMA_URL}/api/chat",
        json={
            "model": config.LLM_MODEL,
            "messages": messages,
            "stream": False,
            "think": False,  # desliga o "pensamento" do qwen3: mais rápido
            "options": {"temperature": 0},
        },
        timeout=600,
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()
