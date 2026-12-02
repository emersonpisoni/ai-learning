"""Roda as tarefas em cada modelo, corrige e salva tudo em results/<modelo>.jsonl.

  uv run run.py                         # todos os modelos de config.MODELS
  uv run run.py qwen3-1.7b qwen3-8b     # só alguns
  uv run run.py --rerun haiku-5.5       # refaz do zero (por padrão, casos já feitos são pulados)
  uv run run.py --regrade               # só corrige de novo as respostas salvas (não chama modelo)

Os casos já respondidos ficam salvos, então dá para interromper e continuar depois sem pagar de novo.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

import config
import graders
from providers import complete


def load_tasks() -> dict:
    return {name: json.loads((config.TASKS_DIR / f"{name}.json").read_text()) for name in config.TASKS}


def grade(task_name: str, task: dict, item: dict, answer: str, workdir) -> tuple[bool, str]:
    if task_name == "classification":
        return graders.grade_classification(answer, item)
    if task_name == "extraction":
        return graders.grade_extraction(answer, item)
    if task_name == "summary":
        return graders.grade_summary(answer, item, task["max_words"])
    if task_name == "code":
        return graders.grade_code(answer, item, workdir)
    return graders.grade_reasoning(answer, item)


def run_case(model_key: str, task_name: str, task: dict, item: dict, workdir) -> dict:
    try:
        result = complete(model_key, task["system"], item["prompt"])
    except Exception as error:  # um erro de rede não deve derrubar a rodada inteira
        return {"model": model_key, "task": task_name, "id": item["id"], "error": f"{type(error).__name__}: {error}"}

    correct, detail = grade(task_name, task, item, result.text, workdir)
    return {
        "model": model_key,
        "task": task_name,
        "id": item["id"],
        "correct": correct and not result.error,
        "detail": result.error or detail,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "seconds": round(result.seconds, 2),
        "cost_usd": config.cost_usd(model_key, result.input_tokens, result.output_tokens),
        "answer": result.text,
    }


def run_model(model_key: str, tasks: dict, rerun: bool) -> None:
    config.RESULTS_DIR.mkdir(exist_ok=True)
    workdir = config.RESULTS_DIR / "code" / model_key
    workdir.mkdir(parents=True, exist_ok=True)
    output = config.RESULTS_DIR / f"{model_key}.jsonl"
    if rerun and output.exists():
        output.unlink()

    done = set()
    if output.exists():
        done = {json.loads(line)["id"] for line in output.read_text().splitlines()
                if "error" not in json.loads(line)}
        # Linhas com erro são descartadas para serem tentadas de novo.
        output.write_text("".join(line + "\n" for line in output.read_text().splitlines()
                                  if "error" not in json.loads(line)))

    pending = [(name, task, item) for name, task in tasks.items()
               for item in task["items"] if item["id"] not in done]
    print(f"\n== {model_key}: {len(pending)} casos pendentes ==")

    # Local roda um de cada vez (a máquina é uma só); na API dá para paralelizar.
    workers = 1 if config.MODELS[model_key]["provider"] == "ollama" else 4
    with ThreadPoolExecutor(max_workers=workers) as pool, output.open("a") as file:
        futures = [pool.submit(run_case, model_key, name, task, item, workdir) for name, task, item in pending]
        for future in futures:
            row = future.result()
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            if "error" in row:
                print(f"  {row['id']:8} ERRO {row['error'][:100]}")
            else:
                mark = "✓" if row["correct"] else "✗"
                print(f"  {row['id']:8} {mark} {row['seconds']:6.1f}s  {row['detail'][:90]}")


def regrade_model(model_key: str, tasks: dict) -> None:
    """Corrige de novo as respostas já salvas, sem chamar o modelo (útil quando o corretor muda)."""
    output = config.RESULTS_DIR / f"{model_key}.jsonl"
    if not output.exists():
        return
    items = {item["id"]: (name, task, item) for name, task in tasks.items() for item in task["items"]}
    workdir = config.RESULTS_DIR / "code" / model_key
    workdir.mkdir(parents=True, exist_ok=True)

    rows, changed = [], 0
    for row in map(json.loads, output.read_text().splitlines()):
        if "error" not in row and row["id"] in items and row["detail"] != "refusal":
            name, task, item = items[row["id"]]
            correct, detail = grade(name, task, item, row["answer"], workdir)
            if correct != row["correct"]:
                changed += 1
                print(f"  {model_key} {row['id']}: {row['correct']} -> {correct} ({detail[:80]})")
            row["correct"], row["detail"] = correct, detail
        rows.append(row)
    output.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print(f"{model_key}: {changed} casos mudaram")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rerun = "--rerun" in sys.argv
    unknown = [a for a in args if a not in config.MODELS]
    if unknown:
        sys.exit(f"Modelos desconhecidos: {unknown}. Opções: {list(config.MODELS)}")

    tasks = load_tasks()
    for model_key in args or list(config.MODELS):
        if "--regrade" in sys.argv:
            regrade_model(model_key, tasks)
        else:
            run_model(model_key, tasks, rerun)


if __name__ == "__main__":
    main()
