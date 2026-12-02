"""Configurações do estudo. Mude aqui para incluir ou tirar modelos."""
from pathlib import Path

ROOT = Path(__file__).parent
TASKS_DIR = ROOT / "tasks"
RESULTS_DIR = ROOT / "results"

OLLAMA_URL = "http://localhost:11434"

# Esforço de raciocínio dos modelos Claude (low | medium | high). O mesmo para todos, para a
# comparação ser justa. Nos modelos atuais não dá para desligar o "thinking" do Opus; o esforço
# é a alavanca que controla quanto ele pensa (e quantos tokens gasta).
CLAUDE_EFFORT = "medium"

# Preço em US$ por 1 milhão de tokens (entrada, saída). Tabela de preços da Anthropic de nov/2026.
# Modelos locais custam US$ 0: o "custo" deles aparece como tempo e hardware.
MODELS = {
    "qwen3-1.7b": {"provider": "ollama", "id": "qwen3:1.7b", "price": (0, 0)},
    "qwen3-4b": {"provider": "ollama", "id": "qwen3:4b", "price": (0, 0)},
    "qwen3-8b": {"provider": "ollama", "id": "qwen3:8b", "price": (0, 0)},
    "haiku-5.5": {"provider": "anthropic", "id": "claude-haiku-5-5", "price": (0.10, 0.50)},
    "sonnet-5.5": {"provider": "anthropic", "id": "claude-sonnet-5-5", "price": (2.00, 10.00)},
    "opus-5.5": {"provider": "anthropic", "id": "claude-opus-5-5", "price": (4.00, 20.00)},
}

# Ordem das tarefas, da mais fácil para a mais difícil (hipótese).
TASKS = ["classification", "extraction", "summary", "code", "reasoning"]


def cost_usd(model_key: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = MODELS[model_key]["price"]
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000
