"""Corretores automáticos: cada tarefa tem uma correção objetiva, sem opinião de ninguém.

Cada função recebe a resposta do modelo e o caso de teste, e devolve (acertou, detalhe).
"""
import json
import re
import subprocess
import sys
import unicodedata

LABELS = ["bug", "duvida", "sugestao", "cobranca"]


def normalize(text: str) -> str:
    """minúsculas e sem acentos."""
    text = unicodedata.normalize("NFKD", str(text).lower())
    return "".join(c for c in text if not unicodedata.combining(c)).strip()


def grade_classification(answer: str, item: dict) -> tuple[bool, str]:
    words = set(re.findall(r"[a-z]+", normalize(answer)))
    found = [label for label in LABELS if label in words]
    # Certo só se citou exatamente uma categoria, e é a esperada.
    return found == [item["expected"]], ",".join(found) or "nenhuma"


def grade_extraction(answer: str, item: dict) -> tuple[bool, str]:
    match = re.search(r"\{.*\}", answer, re.DOTALL)
    if not match:
        return False, "sem JSON"
    try:
        got = json.loads(match.group())
    except json.JSONDecodeError:
        return False, "JSON inválido"

    expected = item["expected"]
    wrong = []
    for field in ("cliente", "cidade", "data"):
        if normalize(got.get(field, "")) != normalize(expected[field]):
            wrong.append(f"{field}={got.get(field)!r}")
    try:
        if abs(float(got.get("valor")) - expected["valor"]) > 0.01:
            wrong.append(f"valor={got.get('valor')!r}")
    except (TypeError, ValueError):
        wrong.append(f"valor={got.get('valor')!r}")
    return not wrong, "; ".join(wrong) or "ok"


def grade_summary(answer: str, item: dict, max_words: int) -> tuple[bool, str]:
    text = normalize(answer)
    word_count = len(re.findall(r"\w+", text))
    missing = [alternatives[0] for alternatives in item["facts"]
               if not any(normalize(a) in text for a in alternatives)]
    problems = []
    if missing:
        problems.append("faltou: " + ", ".join(missing))
    if word_count > max_words:
        problems.append(f"{word_count} palavras")
    return not problems, "; ".join(problems) or f"ok ({word_count} palavras)"


def _parse_number(text: str):
    match = re.search(r"-?\d[\d.,]*", text)
    if not match:
        return None
    raw = match.group().rstrip(".,")
    if "," in raw:                                   # 1.234,50 -> 1234.50
        raw = raw.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", raw):  # 1.000 -> 1000
        raw = raw.replace(".", "")
    try:
        return float(raw)
    except ValueError:
        return None


def grade_reasoning(answer: str, item: dict) -> tuple[bool, str]:
    lines = [line for line in answer.splitlines() if "RESPOSTA" in line.upper()]
    if not lines:
        return False, "sem linha RESPOSTA"
    final = lines[-1].split(":", 1)[-1].strip()
    expected = item["expected"]
    if isinstance(expected, str):
        ok = re.search(rf"\b{re.escape(normalize(expected))}\b", normalize(final)) is not None
        return ok, final
    number = _parse_number(final)
    return number is not None and abs(number - expected) < 1e-6, final


# Roda o código gerado em outro processo, com tempo limite, e confere cada teste.
_HARNESS = """
import json, sys
tests = json.loads(sys.stdin.read())
namespace = {}
exec(open(sys.argv[1]).read(), namespace)
fn = namespace[sys.argv[2]]
failures = []
for args, expected in tests:
    try:
        result = fn(*args)
        result = json.loads(json.dumps(result))
        if isinstance(expected, dict) and "raises" in expected:
            failures.append(f"{args}: esperava {expected['raises']}")
        elif result != expected:
            failures.append(f"{args}: {result!r} != {expected!r}")
    except Exception as error:
        if not (isinstance(expected, dict) and expected.get("raises") == type(error).__name__):
            failures.append(f"{args}: {type(error).__name__}")
print(json.dumps(failures))
"""


def grade_code(answer: str, item: dict, workdir) -> tuple[bool, str]:
    blocks = re.findall(r"```(?:python)?\n(.*?)```", answer, re.DOTALL)
    code = blocks[0] if blocks else answer
    for forbidden in item.get("forbidden", []):
        if forbidden in code:
            return False, f"usou {forbidden}"

    source = workdir / f"{item['id']}.py"
    source.write_text(code)
    try:
        run = subprocess.run(
            [sys.executable, "-I", "-c", _HARNESS, str(source), item["function"]],
            input=json.dumps(item["tests"]), capture_output=True, text=True, timeout=10,
        )
    except subprocess.TimeoutExpired:
        return False, "tempo esgotado"
    if run.returncode != 0:
        last_line = (run.stderr.strip().splitlines() or ["erro"])[-1]
        return False, last_line[:120]
    failures = json.loads(run.stdout.strip().splitlines()[-1])
    return not failures, "; ".join(failures)[:200] or f"{len(item['tests'])} testes ok"
