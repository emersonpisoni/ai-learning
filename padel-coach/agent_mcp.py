"""O mesmo agente de agent.py, mas as ferramentas vêm de um servidor MCP.

  uv run agent_mcp.py "Jogo há 2 anos, gosto de smash e tenho dor no cotovelo"

A diferença está em duas linhas:
  - as definições das ferramentas vêm de `client.list_tools()`, e não de tools.py;
  - a execução vai por `client.call_tool()`, e não por uma chamada de função local.
O agente não sabe mais COMO as ferramentas funcionam, só que elas existem. Trocar o servidor
(outra loja, outro catálogo) não exige mudar uma linha deste arquivo.
"""
import asyncio
import json
import sys

import anthropic
from mcp import Client

import config
from agent import SYSTEM_PROMPT, Usage
from mcp_client_demo import SERVER, text_of


def to_anthropic_tool(mcp_tool) -> dict:
    """Uma ferramenta MCP vira uma ferramenta da API: nome, descrição e o mesmo JSON Schema."""
    return {"name": mcp_tool.name, "description": mcp_tool.description or "",
            "input_schema": mcp_tool.input_schema}


async def run(user_text: str) -> None:
    claude = anthropic.AsyncAnthropic()
    usage = Usage()
    async with Client(SERVER) as mcp:
        tools = [to_anthropic_tool(t) for t in (await mcp.list_tools()).tools]
        print(f"Ferramentas descobertas no servidor MCP: {[t['name'] for t in tools]}\n")
        messages = [{"role": "user", "content": user_text}]

        for step in range(1, config.MAX_STEPS + 1):
            response = await claude.messages.create(
                model=config.MODEL, max_tokens=16000, system=SYSTEM_PROMPT, tools=tools,
                messages=messages, output_config={"effort": config.EFFORT})
            usage.add(response.usage)
            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason != "tool_use":
                print("\nCOACH >", "\n".join(b.text for b in response.content if b.type == "text"))
                break

            results = []
            for block in response.content:
                if block.type == "tool_use":
                    print(f"  → [{step}] {block.name}({json.dumps(block.input, ensure_ascii=False)[:150]})  via MCP")
                    result = await mcp.call_tool(block.name, block.input)
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": text_of(result), "is_error": bool(result.is_error)})
            messages.append({"role": "user", "content": results})

    print(f"\n[{usage.api_calls} chamadas · US$ {usage.cost_usd(config.MODEL):.4f}]")


if __name__ == "__main__":
    asyncio.run(run(" ".join(sys.argv[1:]) or "Sou iniciante e jogo mais na defesa. Qual raquete você indica?"))
