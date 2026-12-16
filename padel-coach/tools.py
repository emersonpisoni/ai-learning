"""As ferramentas do agente: a definição que o modelo vê e o código que roda quando ele pede.

O modelo NUNCA executa nada. Ele devolve um bloco `tool_use` dizendo "quero chamar X com estes
argumentos"; o nosso código executa e devolve um `tool_result`. Por isso a descrição de cada
ferramenta é tão importante: é só por ela que o modelo sabe quando e como usar.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import catalog
import config
import guide_search
import profile_rules

SHAPES = ["redonda", "lagrima", "diamante"]
HARDNESS = ["macia", "media", "dura"]
BALANCES = ["baixo", "medio", "alto"]
LEVELS = ["iniciante", "intermediario", "avancado"]
PROFILES = ["defensivo", "hibrido", "ofensivo"]

TOOL_DEFINITIONS = [
    {
        "name": "register_profile",
        "description": (
            "Registra o perfil do jogador a partir do que ele contou. Chame assim que tiver as "
            "informações e de novo sempre que ele trouxer algo novo. Use 'nao_informado' para o "
            "que ele não disse; não invente. Devolve as restrições obrigatórias e as preferências "
            "que valem para esse perfil, e o que ainda falta perguntar."
        ),
        # strict: a API garante que a entrada segue o schema exatamente (saída estruturada).
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "level": {"type": "string", "enum": LEVELS + ["nao_informado"],
                          "description": "iniciante: até ~1 ano ou joga pouco; avancado: compete ou domina smash e víbora"},
                "side": {"type": "string", "enum": ["direita", "esquerda", "ambos", "nao_informado"]},
                "style": {"type": "string", "enum": PROFILES + ["nao_informado"]},
                "strength": {"type": "string", "enum": ["baixa", "media", "alta", "nao_informado"],
                             "description": "força física no braço"},
                "arm_injury": {"type": "string", "enum": ["sim", "nao", "nao_informado"],
                               "description": "dor ou lesão no cotovelo, ombro ou punho"},
                "max_budget_brl": {"type": "integer", "description": "orçamento máximo em reais; 0 se não informado"},
                "notes": {"type": "string", "description": "outras preferências ditas pelo jogador, em uma frase"},
            },
            "required": ["level", "side", "style", "strength", "arm_injury", "max_budget_brl", "notes"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_guide",
        "description": (
            "Busca no guia técnico de padel (formato, dureza, balanço, peso, materiais, lesões, "
            "perfis de jogador). Use para justificar uma recomendação ou responder dúvidas técnicas. "
            "Devolve os trechos mais relevantes."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "pergunta ou assunto, em português"}},
            "required": ["query"],
        },
    },
    {
        "name": "search_rackets",
        "description": (
            "Busca raquetes REAIS no catálogo. Recomende somente raquetes devolvidas por esta "
            "ferramenta. Todos os filtros são opcionais. Se um perfil foi registrado, as restrições "
            "obrigatórias dele são aplicadas automaticamente. Devolve o total encontrado e as "
            "melhores opções, ordenadas pelas preferências do perfil."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "shapes": {"type": "array", "items": {"type": "string", "enum": SHAPES}},
                "hardness": {"type": "array", "items": {"type": "string", "enum": HARDNESS}},
                "balances": {"type": "array", "items": {"type": "string", "enum": BALANCES}},
                "levels": {"type": "array", "items": {"type": "string", "enum": LEVELS}},
                "brands": {"type": "array", "items": {"type": "string"}},
                "max_weight_g": {"type": "integer"},
                "max_price_brl": {"type": "integer"},
                "limit": {"type": "integer", "description": "quantas opções devolver (padrão 8)"},
            },
        },
    },
    {
        "name": "record_recommendation",
        "description": (
            "Registra as raquetes que você vai recomendar (de 1 a 3 ids, na ordem de preferência), "
            "ANTES de escrever a resposta final. É o que a aplicação usa para mostrar as raquetes "
            "ao jogador. Só ids devolvidos por search_rackets."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"racket_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 3}},
            "required": ["racket_ids"],
        },
    },
    {
        "name": "get_racket_details",
        "description": "Devolve a ficha completa (materiais, núcleo, fontes, avisos de qualidade dos dados) de raquetes pelo id.",
        "input_schema": {
            "type": "object",
            "properties": {"racket_ids": {"type": "array", "items": {"type": "string"}}},
            "required": ["racket_ids"],
        },
    },
]


@dataclass
class Session:
    """Estado da conversa que o código guarda (o modelo não tem memória entre chamadas)."""
    profile: dict | None = None
    rules: dict | None = None
    recommended_ids: set[str] = field(default_factory=set)  # tudo o que a busca já devolveu
    final_recommendation: list[str] = field(default_factory=list)  # o que o agente registrou
    attempted_ids: list[str] = field(default_factory=list)  # tudo o que tentou registrar, até o recusado


def _merge_required(agent_filters: dict, required: dict) -> dict:
    """Combina os filtros pedidos pelo modelo com as restrições obrigatórias do perfil."""
    merged = dict(agent_filters)
    for key, value in required.items():
        if isinstance(value, list):
            merged[key] = value if merged.get(key) is None else [v for v in merged[key] if v in value]
        elif key == "max_weight_g":
            merged[key] = min(merged.get(key) or 999, value)
        elif key == "max_price_brl":
            merged[key] = min(merged.get(key) or 10**9, value)
    return merged


def register_profile(session: Session, args: dict) -> dict:
    session.profile = args
    session.rules = profile_rules.derive(args)
    return {
        "perfil_registrado": args,
        "restricoes_obrigatorias": session.rules["required"],
        "preferencias": session.rules["preferred"],
        "motivos": session.rules["reasons"],
        "falta_perguntar": profile_rules.missing_info(args),
    }


def search_rackets(session: Session, args: dict) -> dict:
    limit = args.pop("limit", None) or 8
    # Filtros vazios vindos do modelo ([] ou 0) são tratados como "não filtrar".
    filters = {k: v for k, v in args.items() if v not in ([], 0, None)}
    applied = []
    if config.ENFORCE_PROFILE_CONSTRAINTS and session.rules:
        filters = _merge_required(filters, session.rules["required"])
        applied = session.rules["reasons"]
    preferences = session.rules["preferred"] if session.rules else {}

    total, rackets = catalog.search(filters, preferences, limit)
    session.recommended_ids.update(r["id"] for r in rackets)
    result = {"total_encontrado": total, "opcoes": [catalog.summary(r) for r in rackets],
              "restricoes_aplicadas_automaticamente": applied}
    if total == 0:
        result["aviso"] = "Nenhuma raquete atende a todos os filtros. Relaxe um filtro opcional ou explique o conflito ao jogador."
    return result


def search_guide(session: Session, args: dict) -> dict:
    return {"trechos": [{"fonte": f"{c['source']} > {c['section']}", "texto": c["text"]}
                        for c in guide_search.search(args["query"])]}


def record_recommendation(session: Session, args: dict) -> dict:
    ids = args["racket_ids"]
    session.attempted_ids += ids
    found = {r["id"]: r for r in catalog.get(ids)}
    unknown = [i for i in ids if i not in found]
    if unknown:
        raise ValueError(f"ids que não existem no catálogo: {unknown}")
    if config.ENFORCE_PROFILE_CONSTRAINTS and session.rules:
        # Segundo guardrail: mesmo que a raquete não tenha vindo da busca, não passa se violar o perfil.
        required = session.rules["required"]
        blocked = [i for i in ids if not catalog.matches(found[i], required)]
        if blocked:
            raise ValueError(f"estas raquetes violam as restrições obrigatórias do perfil "
                             f"({'; '.join(session.rules['reasons'])}): {blocked}")
    session.final_recommendation = ids
    return {"registrado": ids}


def get_racket_details(session: Session, args: dict) -> dict:
    found = catalog.get(args["racket_ids"])
    missing = sorted(set(args["racket_ids"]) - {r["id"] for r in found})
    return {"raquetes": found, "ids_inexistentes": missing}


HANDLERS = {
    "register_profile": register_profile,
    "search_guide": search_guide,
    "search_rackets": search_rackets,
    "get_racket_details": get_racket_details,
    "record_recommendation": record_recommendation,
}


def execute(session: Session, name: str, args: dict) -> tuple[str, bool]:
    """Roda a ferramenta e devolve (conteúdo em JSON, é_erro). Erros voltam ao modelo, não quebram o loop."""
    try:
        result = HANDLERS[name](session, dict(args))
        return json.dumps(result, ensure_ascii=False), False
    except KeyError as error:
        return f"Erro: ferramenta ou campo desconhecido: {error}", True
    except ValueError as error:  # regra de negócio recusada: o modelo lê o motivo e corrige
        return f"Recusado: {error}", True
    except Exception as error:  # ex.: Ollama fora do ar na busca do guia
        return f"Erro ao executar {name}: {type(error).__name__}: {error}", True
