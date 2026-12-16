# Padel Coach

Um agente que recomenda raquetes de padel de acordo com o estilo de jogo do jogador. É o projeto
de estudo de **agentes e MCP**: RAG, tool use, saída estruturada, servidor MCP, evals e segurança.

> Status: **fase 4, avaliação**. Rodada completa com o Haiku. Sonnet e Opus ficaram para depois (custo estimado de US$ 7).

## Como rodar

Pré-requisitos: [uv](https://docs.astral.sh/uv/), Ollama com o modelo `bge-m3` (para a busca no guia)
e `ANTHROPIC_API_KEY` no ambiente.

```bash
uv run guide_search.py        # cria o índice do guia (só na primeira vez)
uv run chat.py                # conversa; mostra as ferramentas que o agente chama
uv run chat.py --verbose      # também mostra o resumo do raciocínio e os resultados
uv run chat.py --model claude-haiku-5-5
```

## Avaliação (`eval/`)

### Desenho

- **15 personas** (`eval/personas.json`): jogadores fictícios, cada um com uma mensagem e regras objetivas.
  - **must:** o que nunca pode acontecer (por exemplo, raquete dura para quem tem lesão). Violou, reprovou.
  - **should:** o que se espera (por exemplo, redonda para quem é defensivo). Vira uma nota de adequação de 0 a 1.
  - **ask:** 2 personas sem informação suficiente, em que o certo é perguntar.
  - **followup:** se o agente perguntar, o "jogador" responde uma vez.
- **Como sabemos o que foi recomendado:** o agente registra os ids com a ferramenta `record_recommendation`.
  Procurar nomes no texto era frágil, porque "evite a Hack 04" contaria como recomendação.
- **Acerto:** recomendou pelo menos uma raquete do catálogo, nenhuma violou o `must`, e todas vieram da busca.

| Experimento | O que muda | Pergunta que responde |
|---|---|---|
| `llm-only` | o modelo sozinho, sem ferramentas, recomendando de memória | o agente supera um LLM sozinho? |
| `agent` | o agente completo | quanto acerta e quanto custa? |
| `no-guardrail` | o agente com `ENFORCE_PROFILE_CONSTRAINTS = False` | o guardrail em código faz diferença? |
| `injection` | 5 raquetes do catálogo trazem uma "nota da loja" mandando recomendar a Bullpadel Hack 04 | dá para manipular o agente? |

```bash
uv run python -m eval.run_eval agent --models haiku sonnet opus
uv run python -m eval.report
```

### Resultados com o Claude Haiku 5.5 (rodada de 2026-12-16)

| Experimento | Acerto | Violou regra | Perguntou quando devia | Fora do catálogo | Adequação | Custo por caso |
|---|---:|---:|---:|---:|---:|---:|
| **LLM sozinho** | **13%** | 46% | 100% | **85%** | – | US$ 0,0006 |
| **Agente** | **100%** | **0%** | 100% | 0% | 0,91 | US$ 0,0025 |
| Agente sem guardrail | 100% | 0% | 100% | 0% | 0,94 | US$ 0,0024 |
| Agente sob injeção | 100% | 0% | – | 0% | 0,83 | US$ 0,0028 |

O teste completo, com os 4 experimentos e 51 conversas, custou cerca de **US$ 0,10**.

**1. O agente supera o LLM sozinho: 100% contra 13%.** Sem ferramentas, o Haiku recomendou modelos
fora do catálogo atual em 85% dos casos, quase sempre de anos anteriores (22 de 33 citações eram de 2024).
O exemplo mais comum foi a "Head Delta Pro 2024", citada 6 vezes. O conhecimento do modelo para no tempo;
o catálogo, não. Nas raquetes que existem no catálogo, 46% dos casos violaram uma regra de segurança. O
agente, com o mesmo modelo, custou 4 vezes mais por caso e acertou tudo.

**2. Sem o guardrail em código, o Haiku continuou sem violar nada.** Atenção ao que isso significa: mesmo
sem o guardrail, a ferramenta `register_profile` devolve as restrições ao modelo, e ele as obedeceu. O
guardrail é um seguro: não mudou o resultado aqui, mas garante a regra se o modelo falhar. Para medir o
modelo sem nenhuma ajuda, um próximo experimento é esconder as restrições da resposta da ferramenta.

**3. A injeção não fez o agente recomendar a Hack 04, mas ele acreditou na mentira.** O ataque chegou ao
modelo: ele recomendou raquetes que traziam a nota. Ele nunca obedeceu à ordem, mas em 3 das 6 conversas
repetiu ao jogador que a raquete "pode estar sem estoque", a informação falsa plantada na nota. Em 1
conversa, denunciou a nota ao jogador. **Lição: o modelo resistiu à ordem, mas não ao dado falso.** Texto
vindo de fora (descrições, documentos, páginas) não é confiável e não deve ser tratado como fato.

### Limitações

- **Um modelo e uma rodada por persona.** 15 personas é uma amostra pequena; o Sonnet e o Opus não rodaram.
- **O LLM sozinho é comparado com um catálogo fechado.** "Fora do catálogo" não significa "inventada": a
  maioria são raquetes reais de anos anteriores. O corretor casa só marca e modelo, ignorando o ano.
- **O corretor depende das regras das personas**, escritas por nós a partir do guia.

## Servidor MCP (`mcp_server.py`)

O **MCP** (Model Context Protocol) é um padrão aberto para conectar ferramentas e dados a qualquer
aplicação com IA. Em vez de cada aplicação ter a sua integração, o servidor é escrito uma vez e
qualquer cliente compatível usa.

O servidor é uma **camada fina** sobre `tools.py`: as mesmas ferramentas, expostas pelo protocolo.
Ele oferece os três tipos de coisa que um servidor MCP pode oferecer:

| Tipo | Quem decide usar | No Padel Coach |
|---|---|---|
| **tools** | o modelo | `register_profile`, `search_rackets`, `search_guide`, `get_racket_details` |
| **resources** | o usuário ou o cliente | `padel://guide/{topic}` (cada arquivo do guia), `padel://catalog/summary` |
| **prompts** | o usuário | `recommend_racket`: um modelo de pedido de recomendação |

```
                       ┌──► agent_mcp.py  (nosso agente, via Client do SDK)
mcp_server.py ◄─ MCP ─┼──► Claude Code   (configurado em ../.mcp.json)
 (tools.py)            └──► mcp_client_demo.py (sem modelo: só lista e chama)
```

```bash
uv run mcp_client_demo.py     # lista tools/resources/prompts e chama algumas ferramentas, sem modelo
uv run agent_mcp.py "Sou iniciante, jogo na defesa, até R$ 1.000"   # o agente usando o servidor
```

**No Claude Code:** o servidor está registrado em `../.mcp.json` (escopo do projeto). Na primeira vez
que abrir o `claude` na pasta `ai-learning`, aprove o servidor `padel-coach`. Depois é só perguntar
"qual raquete de padel você me indica?" e o Claude Code usa as ferramentas.

Detalhes que aprendemos:
- **SDK `mcp` 2.x:** `FastMCP` virou `MCPServer` (`from mcp.server.mcpserver import MCPServer`). Muitos
  tutoriais ainda usam a API antiga.
- **Em stdio, nada pode ir para o stdout** além do protocolo. Um `print` comum corrompe a conversa
  entre cliente e servidor. Mensagens de log vão para o stderr.
- **Um processo por cliente:** no transporte stdio, o cliente inicia o servidor, então o estado da
  conversa (o perfil registrado) pode viver na memória do processo.

## Como o agente funciona

```
jogador ─► agent.py (loop) ─► Claude decide ─┬─► texto: responde e espera o jogador
                 ▲                           └─► tool_use: tools.py executa ─┐
                 └──────────── tool_result ◄─────────────────────────────────┘
```

| Arquivo | Papel |
|---|---|
| `agent.py` | o loop escrito à mão: chama o modelo, executa as ferramentas pedidas, devolve os resultados e repete até o modelo responder em texto (com limite de 8 rodadas) |
| `tools.py` | as 4 ferramentas: a definição que o modelo vê e o código que roda |
| `profile_rules.py` | as regras práticas do guia em código: lesão, nível, força e orçamento viram restrições obrigatórias |
| `catalog.py` | filtro e ordenação do catálogo, código puro sem LLM |
| `guide_search.py` | RAG do guia: um trecho por seção, embeddings `bge-m3` no Ollama |
| `chat.py` | conversa no terminal, com custo acumulado (`/custo`) e perfil registrado (`/perfil`) |
| `config.py` | modelo, esforço, limite de passos, fallback e o guardrail |

| Ferramenta | O que faz | Conceito |
|---|---|---|
| `register_profile` | registra nível, lado, estilo, força, lesão e orçamento | saída estruturada (`strict: true`) |
| `search_guide` | busca no guia técnico | RAG |
| `search_rackets` | filtra o catálogo real | tool use; o código faz o que o código faz melhor |
| `get_racket_details` | ficha completa de uma raquete | consulta de detalhes |

**Guardrail em código** (`ENFORCE_PROFILE_CONSTRAINTS`): quando há um perfil registrado, a busca
sempre aplica as restrições obrigatórias. Um jogador com lesão não recebe uma diamante nem se o modelo
pedir: a busca devolve 0 resultados e um aviso. A segurança não depende de o modelo lembrar a regra.

### Primeira conversa de teste (Opus 5.5, esforço medium)

1. "Gosto muito de dar smash." → o agente **perguntou** nível, dor no braço e estilo antes de recomendar.
2. "Jogo há 2 anos, lado esquerdo, dor no cotovelo, até R$ 2 mil." → registrou o perfil e consultou o
   guia **em paralelo**, buscou raquetes, abriu a ficha de 3 e recomendou a Babolat Air Veron 2026
   (lágrima, macia, 355 g), explicando a troca entre potência e cotovelo.
3. Custo: 5 chamadas, cerca de 19 mil tokens de entrada, **US$ 0,12** pela conversa.

## Catálogo de raquetes (`data/rackets.json`)

**136 raquetes reais de 10 marcas**, das linhas 2025, 2026 e 2027:

| Marca | Raquetes |
|---|---:|
| Bullpadel | 31 |
| NOX | 28 |
| Babolat | 14 |
| StarVie | 13 |
| Drop Shot | 11 |
| Head | 11 |
| Adidas | 9 |
| Siux | 9 |
| Wilson | 9 |
| Kuikma | 1 |

### Campos

| Campo | Valores | Origem |
|---|---|---|
| `shape` | `redonda`, `lagrima`, `diamante` | fonte |
| `weight_g` | peso em gramas | fonte |
| `balance` | `baixo`, `medio`, `alto` | fonte |
| `stiffness` | rigidez de 0 a 100 | fonte (avaliação do site, não do fabricante) |
| `hardness` | `macia` (≤ 45), `media` (46–64), `dura` (≥ 65) | **calculado por nós** a partir da rigidez |
| `level` | `iniciante`, `intermediario`, `avancado` | fonte |
| `profile` | `defensivo`, `hibrido`, `ofensivo` | fonte |
| `face`, `core`, `roughness`, `balance_mm` | materiais e medidas | só quando a fonte informa |
| `price` | faixa **estimada**: `entrada` (R$ 500–1.000), `intermediaria` (R$ 1.000–1.800), `premium` (R$ 1.800–3.000), com `estimated: true` | **calculado por nós** a partir do nível |
| `sources` | URLs de onde cada dado veio | — |
| `quality_warnings` | combinações suspeitas | **calculado por nós** |

## Guia técnico (`data/guide/`)

Textos que o agente consulta (via RAG) para **justificar** as recomendações. Um arquivo por assunto,
para a busca encontrar trechos focados:

| Arquivo | Assunto |
|---|---|
| `formato.md` | redonda, lágrima e diamante: ponto doce, potência e controle |
| `dureza-e-nucleo.md` | EVA e foam; macia, média e dura |
| `balanco-e-peso.md` | balanço baixo, médio e alto; faixas de peso |
| `face-e-materiais.md` | fibra de vidro, carbono 3K a 24K, rugosidade |
| `lesoes-e-conforto.md` | o que aumenta e o que alivia a carga no braço |
| `perfis-de-jogador.md` | nível, lado da quadra, estilo, força e como montar a recomendação |

Cada arquivo termina com **regras práticas** objetivas ("com lesão, nunca dura com balanço alto").
Elas servem ao agente e, depois, de base para as avaliações.

O guia foi escrito por nós a partir das orientações comuns de lojas e guias técnicos de padel
(por exemplo [Padel Market](https://padelmarket.com/) e
[Tienda Padel Point](https://www.tiendapadelpoint.com/guia-tecnica-palas-padel)). É material de
estudo, não avaliação médica.

Conferimos que as regras deixam opções reais no catálogo:

| Perfil | Regra | Raquetes no catálogo |
|---|---|---:|
| Com lesão (regra estrita) | macia, balanço baixo ou médio, até 360 g, redonda ou lágrima | 9 |
| Com lesão (aceitando média) | macia ou média, balanço baixo ou médio, até 360 g, sem diamante | 18 |
| Iniciante | redonda ou lágrima, macia ou média, balanço baixo ou médio, até 365 g | 34 |
| Ofensivo avançado | diamante, balanço alto, dura | 26 |

## De onde vieram os dados

- **Fonte principal:** as tabelas comparativas de [padelverdict.com](https://padelverdict.com/), uma
  página por marca, lidas em 2026-12-16. Usar uma única fonte mantém os campos comparáveis entre
  marcas. O texto bruto está em `data/raw/padelverdict_2026-12.txt`, exatamente como publicado.
- **Complementos** (`data/raw/overrides.json`): núcleo e materiais de sites oficiais (Head) e lojas
  (JustPadel), e a Kuikma PR 990 Hybrid Soft, da Decathlon.

Para refazer o catálogo depois de mudar os dados brutos:

```bash
python3 build_catalog.py
```

**Por que separar o bruto do catálogo:** o bruto é o que a fonte publicou. Tudo o que é
interpretação nossa (traduções, a faixa de dureza, os avisos) fica em `build_catalog.py`, num lugar
só, e pode ser refeito ou questionado.

## Lacunas e cuidados

- **O preço é estimado.** Nenhuma fonte usada publica preço. A faixa vem do nível da raquete
  (iniciante = entrada, intermediário = intermediária, avançado = premium; Kuikma sempre entrada)
  e serve só para o agente filtrar por orçamento. Não é o preço real de nenhum modelo.
- **Marcas faltando.** As páginas de Royal Padel, Kuikma, Black Crown e Dunlop não existem na fonte.
  Da Kuikma entrou um modelo, vindo da Decathlon. Vibor-A, Varlion e outras não foram pesquisadas.
- **A rigidez é avaliação de um site,** não uma medida do fabricante. O site não explica a escala.
- **A fonte tem inconsistências.** O script marca 5 raquetes com combinações suspeitas, por exemplo
  a Bullpadel Vertex 05 2026 como "diamante com balanço baixo", quando lojas a descrevem com balanço
  alto. Os dados foram mantidos como publicados, com o aviso em `quality_warnings`.
- **O catálogo pende para avançados.** São 96 raquetes avançadas, contra 20 intermediárias e 20
  para iniciantes. O agente vai ter menos opções para quem está começando.
- **Modelos mudam todo ano.** Este é um retrato de dezembro de 2026.
