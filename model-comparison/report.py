"""Lê results/*.jsonl, monta as tabelas do estudo e salva results/summary.json.

  uv run report.py

Três perguntas:
  1. Por tarefa: qual a taxa de acerto, o tempo e o custo de cada modelo?
  2. Custo por acerto: quanto custa cada resposta CERTA (a métrica que importa)?
  3. Roteador: se cada tarefa for para o modelo mais barato que dá conta dela, quanto economiza?
"""
import json
import sys
from collections import defaultdict

import config

# Um modelo "dá conta" da tarefa se acerta no máximo TOLERANCE pontos a menos que o melhor.
TOLERANCE = 0.05


def load_rows(only: list[str] | None = None) -> list[dict]:
    rows = []
    for model_key in only or config.MODELS:
        path = config.RESULTS_DIR / f"{model_key}.jsonl"
        if path.exists():
            rows += [r for r in map(json.loads, path.read_text().splitlines()) if "error" not in r]
    return rows


def aggregate(rows: list[dict]) -> dict:
    """stats[task][model] = {accuracy, avg_seconds, avg_output_tokens, cost_per_task, cost_per_correct}"""
    groups = defaultdict(list)
    for row in rows:
        groups[(row["task"], row["model"])].append(row)

    stats = defaultdict(dict)
    for (task, model), items in groups.items():
        n = len(items)
        correct = sum(r["correct"] for r in items)
        cost = sum(r["cost_usd"] for r in items)
        stats[task][model] = {
            "n": n,
            "accuracy": correct / n,
            "avg_seconds": sum(r["seconds"] for r in items) / n,
            "avg_output_tokens": sum(r["output_tokens"] for r in items) / n,
            "cost_per_task": cost / n,
            "cost_per_correct": cost / correct if correct else None,
        }
    return stats


def route(stats: dict, candidates: list[str]) -> dict:
    """Para cada tarefa, o modelo mais barato entre os candidatos que fica perto do melhor."""
    choice = {}
    for task in config.TASKS:
        options = {m: s for m, s in stats.get(task, {}).items() if m in candidates}
        if not options:
            continue
        best = max(s["accuracy"] for s in options.values())
        good_enough = [m for m, s in options.items() if s["accuracy"] >= best - TOLERANCE]
        choice[task] = min(good_enough, key=lambda m: (options[m]["cost_per_task"], options[m]["avg_seconds"]))
    return choice


def money(value) -> str:
    if value is None:
        return "—"
    return f"${value * 1000:.3f}/mil"  # por mil tarefas fica legível


def print_task_tables(stats: dict) -> None:
    for task in config.TASKS:
        if task not in stats:
            continue
        print(f"\n### {task}")
        print(f"{'modelo':12} {'acerto':>7} {'tempo':>7} {'tok.saída':>9} {'custo/tarefa':>16} {'custo/acerto':>16}")
        for model in config.MODELS:
            s = stats[task].get(model)
            if not s:
                continue
            print(f"{model:12} {s['accuracy']:7.0%} {s['avg_seconds']:6.1f}s {s['avg_output_tokens']:9.0f} "
                  f"{money(s['cost_per_task']):>16} {money(s['cost_per_correct']):>16}")


def print_router(stats: dict, candidates: list[str], baseline: str, label: str) -> dict | None:
    present = {m for t in stats for m in stats[t]}
    candidates = [m for m in candidates if m in present]  # só modelos que já têm resultado
    if baseline not in present:
        return None
    choice = route(stats, candidates)
    tasks = [t for t in choice if baseline in stats[t]]
    if not tasks:
        return None

    def totals(pick):
        n = sum(stats[t][baseline]["n"] for t in tasks)
        cost = sum(stats[t][pick(t)]["cost_per_task"] * stats[t][pick(t)]["n"] for t in tasks)
        correct = sum(stats[t][pick(t)]["accuracy"] * stats[t][pick(t)]["n"] for t in tasks)
        return cost, correct / n

    base_cost, base_acc = totals(lambda t: baseline)
    routed_cost, routed_acc = totals(lambda t: choice[t])
    saving = 1 - routed_cost / base_cost if base_cost else 0

    print(f"\n### Roteador ({label})")
    for t in tasks:
        print(f"  {t:15} -> {choice[t]}")
    print(f"  Sempre {baseline}: acerto {base_acc:.0%}, custo ${base_cost:.4f}")
    print(f"  Roteado:        acerto {routed_acc:.0%}, custo ${routed_cost:.4f}  (economia de {saving:.0%})")
    return {"label": label, "baseline": baseline, "choice": choice,
            "baseline_accuracy": base_acc, "baseline_cost": base_cost,
            "routed_accuracy": routed_acc, "routed_cost": routed_cost, "saving": saving}


def main():
    only = [a for a in sys.argv[1:] if a in config.MODELS]  # ex.: uv run report.py haiku-5.5 opus-5.5
    rows = load_rows(only)
    if not rows:
        raise SystemExit("Nenhum resultado. Rode primeiro: uv run run.py")
    stats = aggregate(rows)
    print_task_tables(stats)

    claude = [m for m, c in config.MODELS.items() if c["provider"] == "anthropic"]
    routers = [
        print_router(stats, claude, "opus-5.5", "só Claude"),
        print_router(stats, list(config.MODELS), "opus-5.5", "Claude + locais"),
    ]

    summary = {"stats": stats, "routers": [r for r in routers if r], "effort": config.CLAUDE_EFFORT}
    (config.RESULTS_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nSalvo em {config.RESULTS_DIR / 'summary.json'}")


if __name__ == "__main__":
    main()
