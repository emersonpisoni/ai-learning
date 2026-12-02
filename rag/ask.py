"""Faça perguntas aos documentos.

  uv run ask.py "Qual a garantia da bateria?"
  uv run ask.py "Qual a garantia da bateria?" --context   # mostra os chunks recuperados
  uv run ask.py                                            # modo interativo
"""
import sys

from rag import answer_with_rag
from vector_index import VectorIndex


def ask(index: VectorIndex, question: str, show_context: bool):
    answer, results = answer_with_rag(index, question)
    if show_context:
        print("\n--- Chunks recuperados ---")
        for i, r in enumerate(results, start=1):
            print(f"\n[{i}] {r.document}  (similaridade {r.similarity:.3f})\n{r.text}")
        print("\n--- Resposta ---")
    print(f"\n{answer}\n")
    print("Fontes: " + ", ".join(f"[{i}] {r.document}" for i, r in enumerate(results, start=1)))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    show_context = "--context" in sys.argv
    index = VectorIndex.load()

    if args:
        ask(index, " ".join(args), show_context)
        return

    print("Pergunte sobre a Ventura Bikes (Ctrl+C para sair).")
    while True:
        try:
            question = input("\n> ").strip()
        except (KeyboardInterrupt, EOFError):
            break
        if question:
            ask(index, question, show_context)


if __name__ == "__main__":
    main()
