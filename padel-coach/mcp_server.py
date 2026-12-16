"""Servidor MCP do Padel Coach.

Expõe as MESMAS ferramentas do agente (tools.py) pelo protocolo MCP, para qualquer cliente
compatível usar: o Claude Code, o Claude Desktop ou o nosso próprio agente (agent_mcp.py).

  uv run mcp_server.py      # fala MCP por stdin/stdout (o cliente é quem inicia este processo)

O MCP tem três tipos de coisa que um servidor oferece:
  - tools:     ações que o MODELO decide chamar (buscar raquetes, registrar o perfil)
  - resources: dados que o CLIENTE/USUÁRIO escolhe anexar ao contexto (o guia, o catálogo)
  - prompts:   modelos de conversa prontos que o USUÁRIO escolhe usar (um "/comando")
"""
from __future__ import annotations

import json
from typing import Literal

from mcp.server.mcpserver import MCPServer

import catalog
import config
import tools

server = MCPServer(
    name="padel-coach",
    instructions=(
        "Ferramentas para recomendar raquetes de padel reais. Registre o perfil do jogador com "
        "register_profile, busque com search_rackets e recomende somente raquetes devolvidas por ela. "
        "Use search_guide para embasar a explicação. Os preços são faixas estimadas."
    ),
)

# Um processo stdio atende um cliente, então o estado da conversa pode viver aqui.
session = tools.Session()

Shape = Literal["redonda", "lagrima", "diamante"]
Hardness = Literal["macia", "media", "dura"]
Balance = Literal["baixo", "medio", "alto"]
Level = Literal["iniciante", "intermediario", "avancado"]


# ---------- tools: o modelo decide quando chamar ----------

@server.tool()
def register_profile(
    level: Literal["iniciante", "intermediario", "avancado", "nao_informado"],
    side: Literal["direita", "esquerda", "ambos", "nao_informado"],
    style: Literal["defensivo", "hibrido", "ofensivo", "nao_informado"],
    strength: Literal["baixa", "media", "alta", "nao_informado"],
    arm_injury: Literal["sim", "nao", "nao_informado"],
    max_budget_brl: int = 0,
    notes: str = "",
) -> dict:
    """Registra o perfil do jogador a partir do que ele contou. Use 'nao_informado' para o que ele
    não disse; não invente. max_budget_brl = 0 quando não informado. Devolve as restrições
    obrigatórias e as preferências do perfil, e o que ainda falta perguntar."""
    return tools.register_profile(session, locals())


@server.tool()
def search_rackets(
    shapes: list[Shape] | None = None,
    hardness: list[Hardness] | None = None,
    balances: list[Balance] | None = None,
    levels: list[Level] | None = None,
    brands: list[str] | None = None,
    max_weight_g: int | None = None,
    max_price_brl: int | None = None,
    limit: int = 8,
) -> dict:
    """Busca raquetes REAIS no catálogo (136 modelos, 10 marcas). Recomende somente raquetes
    devolvidas por esta ferramenta. Filtros opcionais. Se um perfil foi registrado, as restrições
    obrigatórias dele são aplicadas automaticamente."""
    return tools.search_rackets(session, locals())


@server.tool()
def search_guide(query: str) -> dict:
    """Busca no guia técnico de padel (formato, dureza, balanço, peso, materiais, lesões, perfis)."""
    return tools.search_guide(session, {"query": query})


@server.tool()
def get_racket_details(racket_ids: list[str]) -> dict:
    """Devolve a ficha completa de raquetes pelo id (materiais, fontes, avisos de qualidade)."""
    return tools.get_racket_details(session, {"racket_ids": racket_ids})


@server.tool()
def record_recommendation(racket_ids: list[str]) -> dict:
    """Registra as raquetes recomendadas (1 a 3 ids, na ordem de preferência) antes da resposta
    final. Só ids devolvidos por search_rackets."""
    return tools.record_recommendation(session, {"racket_ids": racket_ids})


# ---------- resources: o usuário/cliente escolhe anexar ----------

@server.resource("padel://guide/{topic}", mime_type="text/markdown")
def guide(topic: str) -> str:
    """Um arquivo do guia técnico. Tópicos: formato, dureza-e-nucleo, balanco-e-peso,
    face-e-materiais, lesoes-e-conforto, perfis-de-jogador."""
    path = config.GUIDE_DIR / f"{topic}.md"
    if not path.exists():
        raise ValueError(f"tópico desconhecido: {topic}")
    return path.read_text()


@server.resource("padel://catalog/summary", mime_type="application/json")
def catalog_summary() -> str:
    """Resumo do catálogo: quantas raquetes por marca, formato, dureza e nível."""
    rackets = catalog.load()
    counts = {}
    for field in ("brand", "shape", "hardness", "level"):
        counts[field] = {}
        for r in rackets:
            counts[field][r[field]] = counts[field].get(r[field], 0) + 1
    return json.dumps({"total": len(rackets), **counts}, ensure_ascii=False, indent=2)


# ---------- prompts: modelos de conversa que o usuário escolhe ----------

@server.prompt()
def recommend_racket(player_description: str) -> str:
    """Pede uma recomendação de raquete a partir da descrição do jogador."""
    return (
        "Recomende de 2 a 3 raquetes de padel para este jogador, usando as ferramentas do "
        "padel-coach: registre o perfil, busque no catálogo e embase com o guia. Se faltar nível, "
        "lesão ou estilo, pergunte antes. Ligue cada característica ao que o jogador disse.\n\n"
        f"Jogador: {player_description}"
    )


if __name__ == "__main__":
    server.run("stdio")
