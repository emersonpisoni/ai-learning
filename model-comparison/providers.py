"""Uma função para chamar qualquer modelo, local (Ollama) ou Claude (API da Anthropic).

Todas devolvem o mesmo formato, para o resto do código não saber de onde veio a resposta.
"""
import time
from dataclasses import dataclass

import anthropic
import requests

import config


@dataclass
class Completion:
    text: str
    input_tokens: int
    output_tokens: int   # nos modelos Claude inclui os tokens de "thinking", que também são cobrados
    seconds: float
    error: str = ""


_claude_client = None


def complete(model_key: str, system: str, prompt: str) -> Completion:
    model = config.MODELS[model_key]
    if model["provider"] == "ollama":
        return _ollama(model["id"], system, prompt)
    return _claude(model["id"], system, prompt)


def _ollama(model_id: str, system: str, prompt: str) -> Completion:
    start = time.perf_counter()
    response = requests.post(
        f"{config.OLLAMA_URL}/api/chat",
        json={
            "model": model_id,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "think": False,  # sem "pensamento": o modo mais barato e rápido do qwen3
            "options": {"temperature": 0, "num_predict": 4096},  # limite: modelos pequenos às vezes entram em loop
        },
        timeout=600,
    )
    response.raise_for_status()
    data = response.json()
    return Completion(
        text=data["message"]["content"].strip(),
        input_tokens=data.get("prompt_eval_count", 0),
        output_tokens=data.get("eval_count", 0),
        seconds=time.perf_counter() - start,
    )


def _claude(model_id: str, system: str, prompt: str) -> Completion:
    global _claude_client
    if _claude_client is None:
        # Lê a chave de ANTHROPIC_API_KEY.
        _claude_client = anthropic.Anthropic()

    start = time.perf_counter()
    # Sem "fallbacks" de propósito: num benchmark, a resposta tem que vir do modelo que estamos medindo.
    response = _claude_client.messages.create(
        model=model_id,
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": config.CLAUDE_EFFORT},
    )
    seconds = time.perf_counter() - start

    error = "refusal" if response.stop_reason == "refusal" else ""
    text = "".join(block.text for block in response.content if block.type == "text")
    return Completion(
        text=text.strip(),
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        seconds=seconds,
        error=error,
    )
