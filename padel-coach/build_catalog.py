"""Monta data/rackets.json a partir dos dados brutos em data/raw/.

  python3 build_catalog.py

Separar bruto e catálogo é de propósito: o bruto é exatamente o que a fonte publicou; tudo o que
é interpretação nossa (traduções, dureza, avisos) acontece aqui, num lugar só, e pode ser refeito.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).parent
RAW_DIR = ROOT / "data" / "raw"
OUTPUT = ROOT / "data" / "rackets.json"

SHAPES = {"Round": "redonda", "Drop": "lagrima", "Diamond": "diamante"}
BALANCES = {"low": "baixo", "medium": "medio", "high": "alto"}
LEVELS = {"Beginner": "iniciante", "Intermediate": "intermediario", "Advanced": "avancado"}
PROFILES = {"Defender": "defensivo", "Hybrid": "hibrido", "Attacker": "ofensivo"}


def hardness_from_stiffness(stiffness: int | None) -> str | None:
    """Converte a rigidez 0-100 da fonte em três faixas. Os cortes são uma escolha nossa, não da fonte."""
    if stiffness is None:
        return None
    if stiffness <= 45:
        return "macia"
    if stiffness <= 64:
        return "media"
    return "dura"


# Preço ESTIMADO, por faixa: as fontes não publicam preço. Valores aproximados de lojas brasileiras
# em 2026, só para o agente conseguir filtrar por orçamento. Não use como preço real.
PRICE_TIERS = {
    "entrada": (500, 1000),
    "intermediaria": (1000, 1800),
    "premium": (1800, 3000),
}
LEVEL_TO_TIER = {"iniciante": "entrada", "intermediario": "intermediaria", "avancado": "premium"}
BUDGET_BRANDS = {"Kuikma"}  # marcas próprias de loja, mais baratas que o nível sugere


def estimate_price(brand: str, level: str) -> dict:
    tier = "entrada" if brand in BUDGET_BRANDS else LEVEL_TO_TIER[level]
    low, high = PRICE_TIERS[tier]
    return {"tier": tier, "min_brl": low, "max_brl": high, "estimated": True}


def slug(*parts) -> str:
    text = unicodedata.normalize("NFKD", " ".join(str(p) for p in parts).lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def optional(value: str) -> str | None:
    return None if value.strip() == "?" else value.strip()


def parse_raw(path: Path) -> list[dict]:
    rackets, source_url = [], None
    for line in path.read_text().splitlines():
        if line.startswith("## "):
            source_url = line[3:].strip()
            continue
        if not line.strip() or line.startswith("#"):
            continue
        brand, model, year, shape, weight, balance, stiffness, level, profile, face, core = \
            [c.strip() for c in line.split("|")]
        rackets.append({
            "brand": brand, "model": model, "year": int(year), "shape": shape,
            "weight_g": int(weight), "balance": balance, "stiffness": int(stiffness),
            "level": level, "profile": profile, "face": optional(face), "core": optional(core),
            "source": source_url,
        })
    return rackets


def normalize(raw: dict) -> dict:
    stiffness = raw.get("stiffness")
    return {
        "id": slug(raw["brand"], raw["model"], raw["year"]),
        "brand": raw["brand"],
        "model": raw["model"],
        "year": raw["year"],
        "shape": SHAPES[raw["shape"]],
        "weight_g": raw["weight_g"],
        "balance": BALANCES[raw["balance"]],
        "balance_mm": raw.get("balance_mm"),
        "stiffness": stiffness,
        "hardness": raw.get("hardness") or hardness_from_stiffness(stiffness),
        "level": LEVELS[raw["level"]],
        "profile": PROFILES[raw["profile"]],
        "face": raw.get("face"),
        "core": raw.get("core"),
        "roughness": raw.get("roughness"),
        "price": estimate_price(raw["brand"], LEVELS[raw["level"]]),
        "notes": raw.get("notes"),
        "sources": [raw["source"]],
    }


def quality_warnings(racket: dict) -> list[str]:
    """Combinações que contrariam o que se espera de uma raquete. Não corrigimos: só avisamos."""
    warnings = []
    if racket["shape"] == "diamante" and racket["balance"] == "baixo":
        warnings.append("diamante com balanço baixo (diamante costuma ter balanço alto)")
    if racket["shape"] == "redonda" and racket["balance"] == "alto":
        warnings.append("redonda com balanço alto (redonda costuma ter balanço baixo)")
    if racket["shape"] == "redonda" and racket["profile"] == "ofensivo":
        warnings.append("redonda classificada como ofensiva")
    if racket["level"] == "iniciante" and racket["hardness"] == "dura":
        warnings.append("dura indicada para iniciante")
    return warnings


def main():
    overrides = json.loads((RAW_DIR / "overrides.json").read_text())
    rackets = []
    for path in sorted(RAW_DIR.glob("*.txt")):
        rackets += [normalize(r) for r in parse_raw(path)]
    rackets += [normalize(r) for r in overrides["add"]]

    rackets = [r for r in rackets if r["id"] not in overrides["exclude"]]
    by_id = {r["id"]: r for r in rackets}
    if len(by_id) != len(rackets):
        raise SystemExit("IDs repetidos no catálogo")

    for racket_id, extra in overrides["enrich"].items():
        racket = by_id[racket_id]  # KeyError aqui = override apontando para raquete que não existe
        for field, value in extra.items():
            if field == "source":
                racket["sources"].append(value)
            else:
                racket[field] = value

    for racket in rackets:
        racket["quality_warnings"] = quality_warnings(racket)

    rackets.sort(key=lambda r: (r["brand"].lower(), r["model"].lower(), r["year"]))
    OUTPUT.write_text(json.dumps(rackets, indent=2, ensure_ascii=False) + "\n")

    print(f"{len(rackets)} raquetes salvas em {OUTPUT.relative_to(ROOT)}")
    for field in ("brand", "shape", "hardness", "level", "profile", "year", "price"):
        counts = {}
        for r in rackets:
            key = r[field]["tier"] if field == "price" else r[field]
            counts[key] = counts.get(key, 0) + 1
        print(f"  {field:9}", ", ".join(f"{k}: {v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])))
    flagged = [r for r in rackets if r["quality_warnings"]]
    print(f"\n{len(flagged)} raquetes com aviso de qualidade:")
    for r in flagged:
        print(f"  {r['id']}: {'; '.join(r['quality_warnings'])}")


if __name__ == "__main__":
    main()
