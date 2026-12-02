"""A prova de que o RAG funciona: a mesma pergunta, sem e com RAG.

  uv run compare.py "Quantos dias tenho para desistir da compra?"
"""
import sys

from rag import answer_with_rag, answer_without_rag
from vector_index import VectorIndex

DEFAULT_QUESTION = "Quanto custa a mensalidade do plano Trilha da Ventura Livre?"


def main():
    question = " ".join(sys.argv[1:]) or DEFAULT_QUESTION
    print(f"Pergunta: {question}\n")

    print("=== SEM RAG (o modelo só sabe o que aprendeu no treino) ===")
    print(answer_without_rag(question))

    print("\n=== COM RAG (o modelo recebe os trechos relevantes) ===")
    answer, results = answer_with_rag(VectorIndex.load(), question)
    print(answer)
    print("\nFontes: " + ", ".join(sorted({r.document for r in results})))


if __name__ == "__main__":
    main()
