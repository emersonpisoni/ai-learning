"""Avalia o RAG com perguntas cujas respostas conhecemos.

Duas partes, medidas separadamente (é assim que se depura um RAG):
  1. BUSCA: o chunk do documento certo apareceu entre os top-k?
     - Hit@k: % de perguntas em que o documento certo veio entre os k primeiros.
     - MRR (Mean Reciprocal Rank): média de 1/posição do primeiro acerto. 1.0 = sempre em 1º lugar.
  2. RESPOSTA: o texto gerado contém os fatos esperados?

  uv run evaluate.py                    # busca + resposta
  uv run evaluate.py --retrieval-only   # só a busca (rápido, sem chamar o LLM)
"""
import json
import sys
import time
import unicodedata

import config
from rag import answer_with_rag
from vector_index import VectorIndex


def normalize_text(text: str) -> str:
    """minúsculas e sem acentos, para comparar com tolerância."""
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def contains(answer: str, expected: str) -> bool:
    a, e = normalize_text(answer), normalize_text(expected)
    # tolera ponto de milhar: "18.500" == "18500"
    return e in a or e.replace(".", "") in a.replace(".", "")


def main():
    retrieval_only = "--retrieval-only" in sys.argv
    cases = json.loads((config.ROOT / "eval_questions.json").read_text())
    index = VectorIndex.load()

    retrieval_hits, reciprocal_rank_sum, retrieval_total = 0, 0.0, 0
    correct_answers = 0
    start = time.time()

    for case in cases:
        expected_doc = case["expected_document"]
        line = f"- {case['question']}\n    "

        if retrieval_only:
            results = index.search(case["question"])
        else:
            answer, results = answer_with_rag(index, case["question"])

        if expected_doc:  # perguntas sem resposta nos documentos não entram na métrica de busca
            retrieval_total += 1
            documents = [r.document for r in results]
            if expected_doc in documents:
                rank = documents.index(expected_doc) + 1
                retrieval_hits += 1
                reciprocal_rank_sum += 1 / rank
                line += f"busca: OK (posição {rank})"
            else:
                line += f"busca: ERROU (veio {documents[0]})"
        else:
            line += "busca: (sem documento esperado)"

        if not retrieval_only:
            missing = [e for e in case["answer_must_contain"] if not contains(answer, e)]
            if missing:
                line += f" | resposta: ERROU, faltou {missing}\n    -> {answer[:200]!r}"
            else:
                correct_answers += 1
                line += " | resposta: OK"
        print(line)

    print("\n" + "=" * 60)
    print(f"Config: chunking={config.CHUNKING_STRATEGY}, tamanho={config.CHUNK_SIZE}, "
          f"top_k={config.TOP_K}, embedding={config.EMBEDDING_MODEL}")
    print(f"Hit@{config.TOP_K}: {retrieval_hits}/{retrieval_total} = {retrieval_hits / retrieval_total:.0%}")
    print(f"MRR:    {reciprocal_rank_sum / retrieval_total:.3f}")
    if not retrieval_only:
        print(f"Respostas corretas: {correct_answers}/{len(cases)} = {correct_answers / len(cases):.0%}")
    print(f"Tempo: {time.time() - start:.0f}s")


if __name__ == "__main__":
    main()
