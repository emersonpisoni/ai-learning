"""Conversa com o servidor MCP como um cliente faria, sem nenhum modelo no meio.

  uv run mcp_client_demo.py

Mostra o que o servidor oferece (tools, resources, prompts) e chama algumas ferramentas. É o mesmo
diálogo que o Claude Code tem com o servidor, só que visível.
"""
import asyncio
import json
import sys

from mcp import Client, StdioServerParameters

import config

SERVER = StdioServerParameters(command=sys.executable, args=[str(config.ROOT / "mcp_server.py")],
                               cwd=str(config.ROOT))


def text_of(result) -> str:
    return "".join(getattr(c, "text", "") for c in result.content)


async def main():
    async with Client(SERVER) as client:
        tools = (await client.list_tools()).tools
        print(f"TOOLS ({len(tools)}):")
        for tool in tools:
            params = ", ".join(tool.input_schema.get("properties", {}))
            print(f"  {tool.name}({params})")

        resources = (await client.list_resources()).resources
        templates = (await client.list_resource_templates()).resource_templates
        print(f"\nRESOURCES: {[str(r.uri) for r in resources]} + templates {[t.uri_template for t in templates]}")
        prompts = (await client.list_prompts()).prompts
        print(f"PROMPTS: {[p.name for p in prompts]}")

        print("\nCHAMADA register_profile (intermediário, ofensivo, com lesão, até R$ 2000):")
        result = await client.call_tool("register_profile", {
            "level": "intermediario", "side": "esquerda", "style": "ofensivo", "strength": "media",
            "arm_injury": "sim", "max_budget_brl": 2000, "notes": "gosta de smash"})
        print("  motivos:", json.loads(text_of(result))["motivos"])

        print("\nCHAMADA search_rackets(shapes=['diamante']) com o perfil acima:")
        result = json.loads(text_of(await client.call_tool("search_rackets", {"shapes": ["diamante"]})))
        print(f"  {result['total_encontrado']} encontradas · aviso: {result.get('aviso', '-')}")

        print("\nCHAMADA search_rackets() sem filtro extra:")
        result = json.loads(text_of(await client.call_tool("search_rackets", {"limit": 3})))
        for option in result["opcoes"]:
            print(f"  {option['nome']} · {option['formato']}, {option['dureza']}, {option['peso_g']} g")

        guide = await client.read_resource("padel://guide/lesoes-e-conforto")
        print(f"\nRESOURCE padel://guide/lesoes-e-conforto: {len(guide.contents[0].text)} caracteres")


if __name__ == "__main__":
    asyncio.run(main())
