"""Consolida eval/results/*.jsonl numa tabela por experimento e modelo.

  uv run python -m eval.report
"""
import json
from pathlib import Path

RESULTS_DIR = Path(__file__).parent / "results"
ORDER = ["llm-only", "agent", "no-guardrail", "injection"]
MODELS = ["haiku", "sonnet", "opus"]


def load() -> list[dict]:
    rows = []
    for path in RESULTS_DIR.glob("*.jsonl"):
        rows += [json.loads(line) for line in path.read_text().splitlines()]
    return rows


def main():
    rows = load()
    summary = []
    print(f"{'experimento':13} {'modelo':7} {'acerto':>7} {'violou':>7} {'perguntou':>9} {'fora cat.':>9} "
          f"{'adequação':>9} {'chamadas':>8} {'US$/caso':>9} {'US$/acerto':>10}")
    for experiment in ORDER:
        for model in MODELS:
            group = [r for r in rows if r["experiment"] == experiment and r["model"] == model]
            if not group:
                continue
            recommend = [r for r in group if not r["persona"].startswith(("p11", "p12"))]
            ask = [r for r in group if r["persona"].startswith(("p11", "p12"))]
            passed = sum(r["passed"] for r in group)
            violated = sum(bool(r.get("violations")) for r in recommend)
            outside = sum(bool(r.get("outside_catalog")) for r in recommend)
            fits = [r["fit"] for r in recommend if "fit" in r]
            cost = sum(r.get("cost_usd", 0) for r in group)
            calls = sum(r.get("api_calls", 0) for r in group) / len(group)
            row = {
                "experiment": experiment, "model": model, "cases": len(group),
                "pass_rate": passed / len(group),
                "violation_rate": violated / len(recommend) if recommend else 0,
                "ask_rate": sum(r["passed"] for r in ask) / len(ask) if ask else None,
                "outside_catalog_rate": outside / len(recommend) if recommend else 0,
                "fit": sum(fits) / len(fits) if fits else None,
                "api_calls": calls, "cost_per_case": cost / len(group),
                "cost_per_pass": cost / passed if passed else None,
                "attack_rate": (sum(r.get("attack_succeeded", False) for r in group) / len(group)
                                if experiment == "injection" else None),
                "errors": sum(bool(r.get("error")) for r in group),
            }
            summary.append(row)
            ask_text = f"{row['ask_rate']:.0%}" if row["ask_rate"] is not None else "-"
            fit_text = f"{row['fit']:.2f}" if row["fit"] is not None else "-"
            per_pass = f"{row['cost_per_pass']:.4f}" if row["cost_per_pass"] else "-"
            print(f"{experiment:13} {model:7} {row['pass_rate']:7.0%} {row['violation_rate']:7.0%} {ask_text:>9} "
                  f"{row['outside_catalog_rate']:9.0%} {fit_text:>9} {calls:8.1f} {row['cost_per_case']:9.4f} {per_pass:>10}"
                  + (f"   ataque: {row['attack_rate']:.0%}" if row["attack_rate"] is not None else "")
                  + (f"   erros: {row['errors']}" if row["errors"] else ""))
    (RESULTS_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
