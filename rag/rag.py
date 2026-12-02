"""Etapa 2 do RAG (online): pergunta -> buscar chunks -> montar prompt -> LLM responde."""
from ollama_client import generate
from vector_index import SearchResult, VectorIndex

SYSTEM_PROMPT = """Você é o assistente da Ventura Bikes.
Responda SOMENTE com base nos trechos fornecidos.
Cite a fonte de cada informação no formato [1], [2]...
Se a resposta não estiver nos trechos, diga exatamente: "Não encontrei essa informação nos documentos."
Seja direto e responda em português."""


def build_prompt(question: str, results: list[SearchResult]) -> str:
    excerpts = "\n\n".join(
        f"[{i}] (fonte: {r.document})\n{r.text}" for i, r in enumerate(results, start=1)
    )
    return f"Trechos:\n\n{excerpts}\n\nPergunta: {question}"


def answer_with_rag(index: VectorIndex, question: str) -> tuple[str, list[SearchResult]]:
    results = index.search(question)
    answer = generate(build_prompt(question, results), system=SYSTEM_PROMPT)
    return answer, results


def answer_without_rag(question: str) -> str:
    return generate(question, system="Responda em português, de forma direta.")
