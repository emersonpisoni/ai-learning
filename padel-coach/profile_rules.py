"""Transforma o perfil do jogador em restrições e preferências para a busca no catálogo.

As regras vêm das "regras práticas" do guia (data/guide/). Ficam em código, e não só no prompt,
porque segurança não pode depender de o modelo lembrar: quem tem lesão NUNCA deve receber uma
raquete dura com balanço alto, mesmo que o modelo se distraia.

- required: restrições obrigatórias (filtram o catálogo)
- preferred: preferências (só ordenam o resultado)
"""
from __future__ import annotations

ALL_SHAPES = ["redonda", "lagrima", "diamante"]


def _intersect(current: list[str] | None, allowed: list[str]) -> list[str]:
    return allowed if current is None else [v for v in current if v in allowed]


def derive(profile: dict) -> dict:
    required: dict = {}
    preferred: dict = {"shapes": [], "hardness": [], "balances": [], "profiles": []}
    reasons: list[str] = []

    def restrict(key: str, allowed: list[str], reason: str):
        required[key] = _intersect(required.get(key), allowed)
        reasons.append(reason)

    def cap_weight(limit: int, reason: str):
        required["max_weight_g"] = min(required.get("max_weight_g", 999), limit)
        reasons.append(reason)

    if profile["arm_injury"] == "sim":
        restrict("shapes", ["redonda", "lagrima"], "lesão: sem diamante")
        restrict("hardness", ["macia", "media"], "lesão: sem dureza dura")
        restrict("balances", ["baixo", "medio"], "lesão: sem balanço alto")
        cap_weight(360, "lesão: até 360 g")
        preferred["hardness"].append("macia")

    if profile["level"] == "iniciante":
        restrict("shapes", ["redonda", "lagrima"], "iniciante: redonda ou lágrima")
        restrict("hardness", ["macia", "media"], "iniciante: macia ou média")
        restrict("balances", ["baixo", "medio"], "iniciante: balanço baixo ou médio")
        cap_weight(365, "iniciante: até 365 g")
        required["levels"] = ["iniciante", "intermediario"]

    if profile["strength"] == "baixa":
        restrict("hardness", ["macia", "media"], "pouca força: sem dureza dura")
        cap_weight(360, "pouca força: até 360 g")

    if profile["max_budget_brl"] > 0:
        required["max_price_brl"] = profile["max_budget_brl"]
        reasons.append(f"orçamento: até R$ {profile['max_budget_brl']}")

    style = profile["style"]
    if style == "defensivo":
        preferred["shapes"] += ["redonda"]
        preferred["balances"] += ["baixo"]
        preferred["profiles"] += ["defensivo"]
    elif style == "hibrido":
        preferred["shapes"] += ["lagrima"]
        preferred["balances"] += ["medio"]
        preferred["profiles"] += ["hibrido"]
    elif style == "ofensivo":
        preferred["shapes"] += ["diamante"] if profile["level"] == "avancado" else ["lagrima"]
        preferred["balances"] += ["alto"] if profile["level"] == "avancado" else ["medio"]
        preferred["profiles"] += ["ofensivo"]

    # Com lesão, a preferência por macia (definida acima) vale sozinha: o nível não a dilui.
    if profile["arm_injury"] != "sim":
        if profile["level"] == "avancado":
            preferred["hardness"] += ["media", "dura"]
        elif profile["level"] == "intermediario":
            preferred["hardness"] += ["media"]

    return {"required": required, "preferred": preferred, "reasons": reasons}


def missing_info(profile: dict) -> list[str]:
    """O que ainda vale perguntar ao jogador antes de recomendar."""
    labels = {"level": "nível de jogo", "arm_injury": "lesão ou dor no braço", "style": "estilo de jogo"}
    return [label for field, label in labels.items() if profile[field] == "nao_informado"]
