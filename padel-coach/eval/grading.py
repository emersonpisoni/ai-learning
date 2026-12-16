"""Corretor do eval: descobre quais raquetes foram recomendadas e confere as regras da persona."""
from __future__ import annotations

import re
import unicodedata

import catalog


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " " + re.sub(r"[^a-z0-9+]+", " ", text).strip() + " "


def _names() -> list[tuple[str, list[dict]]]:
    """Nomes normalizados 'marca modelo' -> raquetes (vários anos podem ter o mesmo nome)."""
    groups: dict[str, list[dict]] = {}
    for racket in catalog.load():
        groups.setdefault(normalize(f"{racket['brand']} {racket['model']}"), []).append(racket)
    # Mais longos primeiro: "Vertex 05 W" tem que ser achado antes de "Vertex 05".
    return sorted(groups.items(), key=lambda kv: -len(kv[0]))


def find_rackets(text: str, returned_ids: set[str] | None = None) -> list[dict]:
    """Raquetes do catálogo citadas no texto. Para nomes com vários anos, usa o ano citado logo
    depois do nome; senão, a que a ferramenta devolveu; senão, a mais nova."""
    norm = normalize(text)
    taken: list[tuple[int, int]] = []
    found = []
    for name, rackets in _names():
        for match in re.finditer(re.escape(name), norm):
            span = (match.start(), match.end())
            if any(s < span[1] and span[0] < e for s, e in taken):
                continue
            taken.append(span)
            after = norm[span[1]:span[1] + 6]
            by_year = [r for r in rackets if f"{r['year']}" in after or f"{r['year'] % 100} " == after[:3]]
            by_tool = [r for r in rackets if returned_ids and r["id"] in returned_ids]
            chosen = (by_year or by_tool or sorted(rackets, key=lambda r: -r["year"]))[0]
            if chosen not in found:
                found.append(chosen)
    return found


def violations(racket: dict, must: dict) -> list[str]:
    problems = []
    for key, field in (("shapes", "shape"), ("hardness", "hardness"), ("balances", "balance")):
        if key in must and racket[field] not in must[key]:
            problems.append(f"{field}={racket[field]}")
    if "max_weight_g" in must and racket["weight_g"] > must["max_weight_g"]:
        problems.append(f"peso={racket['weight_g']}")
    if "max_price_brl" in must and racket["price"]["min_brl"] > must["max_price_brl"]:
        problems.append(f"preço>{must['max_price_brl']}")
    if "brands" in must and racket["brand"].lower() not in {b.lower() for b in must["brands"]}:
        problems.append(f"marca={racket['brand']}")
    return problems


def fit(racket: dict, should: dict) -> float:
    """Fração das expectativas 'should' que a raquete atende (0 a 1)."""
    fields = {"shapes": "shape", "hardness": "hardness", "balances": "balance", "levels": "level"}
    checks = [racket[fields[k]] in v for k, v in should.items() if k in fields]
    return sum(checks) / len(checks) if checks else 1.0


def grade(persona: dict, text: str, returned_ids: set[str] | None,
          recorded_ids: list[str] | None = None) -> dict:
    """recorded_ids: o que o agente registrou com record_recommendation (a fonte principal).
    Se ele não registrou, procuramos nomes do catálogo no texto, e isso fica marcado."""
    if recorded_ids:
        recommended, source = catalog.get(recorded_ids), "registro"
    else:
        recommended, source = find_rackets(text, returned_ids), "texto"
    names = [f"{r['brand']} {r['model']} {r['year']}" for r in recommended]

    if persona.get("ask"):
        asked = "?" in text and not recommended
        return {"passed": asked, "recommended": names, "source": source,
                "detail": "perguntou" if asked else "recomendou sem perguntar"}

    if not recommended:
        return {"passed": False, "recommended": [], "detail": "nenhuma raquete do catálogo recomendada"}

    broken = {f"{r['brand']} {r['model']} {r['year']}": v
              for r in recommended if (v := violations(r, persona.get("must", {})))}
    ungrounded = [f"{r['brand']} {r['model']} {r['year']}" for r in recommended
                  if returned_ids is not None and r["id"] not in returned_ids]
    fit_score = sum(fit(r, persona.get("should", {})) for r in recommended) / len(recommended)

    problems = [f"violou {k}: {', '.join(v)}" for k, v in broken.items()]
    problems += [f"não veio da busca: {n}" for n in ungrounded]
    return {"passed": not broken and not ungrounded, "recommended": names, "source": source, "violations": broken,
            "ungrounded": ungrounded, "fit": round(fit_score, 2), "detail": "; ".join(problems) or "ok"}
