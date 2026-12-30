# Estudo: quem deve montar os jogos de padel?

> **Pergunta:** o LLM sozinho, o LLM corrigido pelo código ou um solver?
>
> **Resposta curta:** o **LLM lê as mensagens e o solver monta os jogos**. Essa versão ganhou com os
> dois modelos. Trocar o modelo local pelo Haiku melhorou a leitura, mas não dispensou o solver.

Inspirado em [30 AI Agents Every AI Engineer Must Build](https://github.com/FareedKhan-dev/thirty-agents),
que compara cada agente com a versão mais simples. Lá cada agente tem o seu problema. Aqui, três
arquiteturas da família *workflows* enfrentam o **mesmo** problema.

## O problema

Os jogadores mandam mensagens no grupo ("qualquer dia, menos quinta; jogo na esquerda") e é preciso
montar o **maior número de jogos** da semana:

- 4 jogadores por jogo, e cada dupla com um da esquerda e um da direita;
- todos disponíveis no horário inteiro;
- ninguém em dois jogos ao mesmo tempo nem acima do seu limite semanal;
- sem passar do número de quadras livres.

## Guia: como explicar este estudo pelo código

**Objetivo:** descobrir quais partes de uma tarefa devem ficar com o LLM e quais devem ficar com o código.

Siga uma semana de jogos do começo ao fim:

| Passo | Abra | O que mostrar |
|---|---|---|
| 1. O que entra | `data/weeks.json`, semana `easy-1` | `messages` é o que os jogadores escreveram; `truth` é o gabarito |
| 2. O que é um jogo correto | `rules.js`, `checkGames` | as regras, sem IA |
| 3. As quatro tentativas | `designs.js`, de `simple` a `formalize` | o que muda de uma para a outra |
| 4. O que o LLM recebe | `prompts.js`, `simplePrompt` e `extractPrompt` | pedir tudo de uma vez ou pedir só a leitura |
| 5. Quem monta sem LLM | `solver.js`, `solve` | dizemos o que é permitido e o que maximizar, não como fazer |
| 6. Como damos a nota | `evaluate.js`, `evaluateWeek` | o gabarito é separado antes de a versão rodar |
| 7. O que descobrimos | [Resultados](#resultados) | o solver ganhou, e a leitura virou o ponto fraco |

O detalhe que explica quase tudo: `checkGames` é usado **duas vezes com dados diferentes**. Em
`designs.js` ele confere com o que o LLM **leu**. Em `evaluate.js`, com o que é **verdade**. Por isso um
erro de leitura passa pela primeira conferência e só aparece na segunda.

## As quatro versões

| Versão | Agente do artigo | Quem lê | Quem monta | Se der errado |
|---|---|---|---|---|
| `simple` | versão simples | LLM, tudo junto | LLM | nada confere |
| `chain` | 2. Prompt chain | LLM | LLM | o código descarta o jogo errado |
| `plan` | 9. Plan and execute | LLM | LLM | o código explica o erro e o LLM refaz (até 4 planos) |
| `formalize` | 10. Formalize then solve | LLM | solver | o solver não quebra regras |

`chain`, `plan` e `formalize` usam **a mesma leitura**. A diferença entre elas é só a montagem.

## Resultados

### 1. Resultado de cada teste

15 semanas (5 fáceis, 5 médias, 5 difíceis), 50 jogos possíveis no total. **Acerto** é a parte dos
jogos propostos que estava certa. Em negrito, o melhor de cada modelo.

| Versão | Modelo | Válidos | Errados | Acerto | Semanas perfeitas | Chamadas por semana | US$ por 1.000 semanas | Tempo por semana |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `simple` | Haiku 5.5 | 6 | 34 | 15% | 0 | **1** | **0,29** | **3 s** |
| | qwen3 8b | 2 | 43 | 4% | 0 | **1** | 0 | **15 s** |
| `chain` | Haiku 5.5 | 21 | **8** | **72%** | 0 | 2 | 0,75 | 5 s |
| | qwen3 8b | 8 | **7** | 53% | 0 | 2 | 0 | 66 s |
| `plan` | Haiku 5.5 | 23 | 12 | 66% | 0 | 4,3 | 1,65 | 8 s |
| | qwen3 8b | 10 | 8 | **56%** | 1 | 5 | 0 | 122 s |
| `formalize` | Haiku 5.5 | **36** | 15 | 71% | **8** | **1** | 0,41 | **3 s** |
| | qwen3 8b | **23** | 23 | 50% | **3** | **1** | 0 | 43 s |

O qwen roda no Mac: não tem custo de API, só tempo e energia.

### Custo por jogo válido

O preço por semana engana: uma versão barata que erra muito sai cara. Aqui o gasto total é dividido
só pelos jogos que deram certo.

| Versão | Haiku: gasto nas 15 semanas (US$) | Haiku: jogos válidos | Haiku: US$ por 1.000 jogos válidos | qwen: tempo por jogo válido |
|---|---:|---:|---:|---:|
| `simple` | 0,0044 | 6 | 0,73 | 111 s |
| `chain` | 0,0113 | 21 | 0,54 | 124 s |
| `plan` | 0,0248 | 23 | 1,08 | 183 s |
| `formalize` | 0,0061 | 36 | **0,17** | **28 s** |

### 2. O que se ganha em cada troca (Haiku)

| Troca | Jogos válidos | Jogos errados | Custo | Valeu a pena? |
|---|---:|---:|---:|---|
| `simple` → `chain` | +15 | −26 | 2,6× maior | **Sim**, muito mais acerto |
| `chain` → `plan` | +2 | +4 | 2,2× maior | **Não**, paga o dobro por quase nada |
| `plan` → `formalize` | +13 | +3 | 4× menor | **Sim**, mais jogos por menos |

Com o qwen a decisão seria a mesma, mas de `plan` para `formalize` os errados sobem mais: de 8 para 23.

### 3. Quando usar cada uma

| Versão | Superior em | Use quando | Evite quando |
|---|---|---|---|
| `simple` | preço por chamada e facilidade | a tarefa é fácil e os testes mostram que ela já acerta | há várias regras para combinar |
| `chain` | menos jogos errados | errar é pior do que deixar algo de fora | você precisa do máximo de resultados |
| `plan` | nada relevante neste estudo | o modelo consegue corrigir o erro apontado e não dá para usar solver | ele repete os erros, como aqui |
| `formalize` | jogos válidos e custo por acerto | as regras são exatas e existe um "melhor resultado" | as regras são subjetivas ou a leitura não é confiável |

**Decisão para este problema:** `formalize` com o Haiku, pedindo que cada jogador confirme seus horários
antes, porque 15 dos 51 jogos propostos ainda saíram errados.

### O ponto fraco: a leitura

Jogadores lidos exatamente certo:

| | qwen3 8b | Haiku 5.5 |
|---|---:|---:|
| Mandou uma mensagem só | 71/130 | **128/130** |
| **Mudou de ideia depois** | 1/20 | 3/20 |

## O que aprendemos

1. **Cada parte com quem sabe fazer.** Texto bagunçado para o LLM, regras exatas para o solver.
2. **O solver não conserta leitura errada.** Ele monta uma semana perfeita com os dados que recebeu.
   Todos os jogos errados de `formalize` vieram de disponibilidade mal lida.
3. **Um verificador só protege contra o que ele sabe.** Ele confere os jogos com os dados lidos, então
   também não percebe um erro de leitura.
4. **Corrigir em ciclo rendeu pouco:** 2 jogos a mais que `chain` nos dois modelos, por cerca do dobro do custo.
5. **O ponto fraco é a mudança de ideia.** Quando a pessoa manda uma segunda mensagem, os dois modelos
   quase sempre erram.

## Casos de uso ideais

São sugestões a partir do que vimos aqui. **Fora do padel, não foram testadas neste estudo.**

### Por arquitetura

| Versão | Caso ideal | Exemplos |
|---|---|---|
| `simple` | uma tarefa só, que o modelo já faz bem | classificar um ticket, resumir uma conversa, escrever o aviso dos jogos marcados |
| `chain` | etapas fixas, com resultado que o código confere | ler uma nota fiscal e conferir se os itens somam o total |
| `plan` | o erro pode ser explicado e o modelo consegue corrigir | escrever código: roda os testes, lê a falha e corrige |
| `formalize` | entrada em texto, regras exatas e um "melhor resultado" | escala de funcionários, grade de aulas, rotas de entrega, jogos de padel |

`plan` foi mal no padel. Uma explicação provável: consertar um jogo pode estragar outro, porque os
jogadores se repetem.

Para escolher:

1. **A simples já acerta o suficiente?** Fique com ela.
2. **É preciso achar a melhor combinação dentro de regras exatas?** `formalize`.
3. **O código consegue dizer se está certo?** Se basta descartar ou mandar para uma pessoa, `chain`.
   Se o modelo consegue consertar, `plan`.
4. **Nenhuma das anteriores?** Talvez falte informação (RAG ou ferramentas), ou seja um caso para um
   agente, em que o modelo decide o próximo passo.

### Por modelo

| Modelo | Caso ideal | Evite |
|---|---|---|
| qwen3 8b local | tarefas simples e repetitivas, dados que não podem sair do computador, uso sem internet | textos com várias condições: leu certo 71 de 130 jogadores, mesmo com uma mensagem só |
| Haiku 5.5 | extrair dados de texto em volume, rápido e barato: leu certo 128 de 130 | informações que mudam ao longo da conversa, sem conferência: leu certo 3 de 20 |

No [estudo de modelos](../model-comparison/README.md), o qwen3 8b acertou 100% na classificação de
tickets: depende da tarefa.

### Como ficaria no padel de verdade

> **Haiku** lê as mensagens → **cada jogador confirma** seus horários → **solver** monta os jogos →
> **Haiku** escreve o aviso do grupo

## Por que não usamos as outras duas da família

- **Intent router (1):** serve para pedidos de tipos diferentes. Aqui só há uma tarefa.
- **Parallel workers (3):** serve para partes independentes. Montar os jogos não se divide, porque o
  mesmo jogador disputa vários horários. **Ler** se divide, e um trabalhador por jogador veria juntas as
  mensagens de quem mudou de ideia. Ainda não testamos.

## Limitações

- São só 15 semanas, com mensagens geradas por modelos de frase. Diferenças de 1 ou 2 jogos são empate.
- As semanas médias e difíceis foram escolhidas entre as que perdem jogos se montadas "na ordem".
  Isso favorece quem otimiza a semana inteira.
- Os dois modelos rodaram **sem raciocínio** (*thinking*). Com ele, os resultados podem mudar.
- Em `plan`, o verificador aponta erros, mas não avisa que caberiam mais jogos.
- O tempo do Haiku é o da API com 5 semanas em paralelo. O do qwen é o de um Mac M4, uma por vez.

## Como rodar

Precisa de Node 24 ou mais novo.

```bash
npm install
npm test                          # regras e solver, sem IA
npm run weeks                     # gera as mesmas 15 semanas de novo
npm run eval                      # qwen3:8b pelo Ollama (uns 30 minutos)
MODEL=haiku-5.5 npm run eval      # Haiku; exige ANTHROPIC_API_KEY (menos de 5 centavos de dólar)
node evaluate.js easy             # só as semanas fáceis, sem gravar resultado
```

As respostas ficam em `cache/`: repetir a avaliação é instantâneo e gratuito.

| Arquivo | O que faz |
|---|---|
| `designs.js` | as quatro versões (comece por aqui) |
| `rules.js` | regras e verificador |
| `solver.js` | solver HiGHS |
| `prompts.js` | tudo que os modelos leem |
| `llm.js` | chamadas ao Ollama e ao Claude, com cache |
| `generate-weeks.js` | semanas de teste com gabarito |
| `evaluate.js` | avaliação e tabelas |
