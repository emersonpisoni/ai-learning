"""Busca no catálogo de raquetes. Tudo aqui é código determinístico: filtrar por números e
categorias é trabalho que o código faz melhor (exato, rápido e de graça) do que um LLM."""
from __future__ import annotations

import json
from functools import cache

import config


@cache
def load() -> list[dict]:
    return json.loads(config.CATALOG_PATH.read_text())


def matches(racket: dict, filters: dict) -> bool:
    """True se a raquete passa em todos os filtros informados.

    Só None desliga um filtro. Uma lista vazia significa "nada permitido" e não deixa nada passar:
    numa restrição obrigatória, tratar [] como "sem filtro" liberaria justamente o que era proibido.
    """
    checks = {
        "shapes": lambda v: racket["shape"] in v,
        "hardness": lambda v: racket["hardness"] in v,
        "balances": lambda v: racket["balance"] in v,
        "levels": lambda v: racket["level"] in v,
        "profiles": lambda v: racket["profile"] in v,
        "brands": lambda v: racket["brand"].lower() in {b.lower() for b in v},
        "max_weight_g": lambda v: racket["weight_g"] <= v,
        "min_weight_g": lambda v: racket["weight_g"] >= v,
        "max_price_brl": lambda v: racket["price"]["min_brl"] <= v,
    }
    return all(checks[key](value) for key, value in filters.items() if value is not None)


def score(racket: dict, preferences: dict) -> int:
    """Pontua as preferências (não obrigatórias): +1 para cada característica preferida."""
    fields = {"shapes": "shape", "hardness": "hardness", "balances": "balance", "profiles": "profile"}
    return sum(racket[field] in preferences.get(key, []) for key, field in fields.items())


def search(filters: dict, preferences: dict | None = None, limit: int = 8) -> tuple[int, list[dict]]:
    """Filtra, ordena por preferência (e ano mais novo) e devolve (total, primeiras `limit`)."""
    preferences = preferences or {}
    found = [r for r in load() if matches(r, filters)]
    found.sort(key=lambda r: (-score(r, preferences), -r["year"], r["weight_g"]))
    return len(found), found[:limit]


def summary(racket: dict) -> dict:
    """Versão curta para mandar ao modelo: menos tokens, só o que importa para escolher."""
    return {
        "id": racket["id"],
        "nome": f"{racket['brand']} {racket['model']} {racket['year']}",
        "formato": racket["shape"],
        "dureza": racket["hardness"],
        "balanco": racket["balance"],
        "peso_g": racket["weight_g"],
        "nivel": racket["level"],
        "perfil": racket["profile"],
        "faixa_preco": f"R$ {racket['price']['min_brl']}-{racket['price']['max_brl']} (estimado)",
    }


def get(racket_ids: list[str]) -> list[dict]:
    by_id = {r["id"]: r for r in load()}
    return [by_id[i] for i in racket_ids if i in by_id]
