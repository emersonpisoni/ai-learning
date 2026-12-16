"""Conversa com o Padel Coach no terminal.

  uv run chat.py              # mostra as ferramentas que o agente usa
  uv run chat.py --verbose    # também mostra o resumo do raciocínio e o resultado das ferramentas
  uv run chat.py --model claude-haiku-5-5

Comandos durante a conversa: /custo, /perfil, /sair
"""
from __future__ import annotations

import json
import sys

import config
from agent import Agent

GRAY, CYAN, YELLOW, RESET = "\033[90m", "\033[36m", "\033[33m", "\033[0m"


def make_printer(verbose: bool):
    def on_event(kind: str, data):
        if kind == "thinking" and verbose:
            print(f"{GRAY}  💭 {data.strip()[:400]}{RESET}")
        elif kind == "tool_call":
            args = json.dumps(data["input"], ensure_ascii=False)
            print(f"{CYAN}  → [{data['step']}] {data['name']}({args[:200]}){RESET}")
        elif kind == "tool_result":
            mark = "✗" if data["is_error"] else "←"
            if verbose or data["is_error"]:
                print(f"{GRAY}  {mark} {data['content'][:300]}{RESET}")
    return on_event


def main():
    verbose = "--verbose" in sys.argv
    model = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else config.MODEL
    agent = Agent(model=model, on_event=make_printer(verbose))

    print(f"Padel Coach ({model}, esforço {agent.effort}). Conte como você joga. /sair para encerrar.\n")
    while True:
        try:
            user_text = input("você > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user_text:
            continue
        if user_text == "/sair":
            break
        if user_text == "/custo":
            u = agent.usage
            print(f"{YELLOW}{u.api_calls} chamadas · {u.input_tokens} tokens de entrada · "
                  f"{u.output_tokens} de saída · US$ {u.cost_usd(model):.4f}{RESET}\n")
            continue
        if user_text == "/perfil":
            print(json.dumps(agent.session.profile, ensure_ascii=False, indent=2), "\n")
            continue

        answer = agent.send(user_text)
        print(f"\ncoach > {answer}\n")
        print(f"{YELLOW}  (até agora: US$ {agent.usage.cost_usd(model):.4f}){RESET}\n")


if __name__ == "__main__":
    main()
