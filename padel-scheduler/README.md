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

15 semanas (5 fáceis, 5 médias, 5 difíceis), 50 jogos possíveis no total.

| Versão | Jogos válidos: qwen3 8b | Haiku 5.5 | Jogos errados: qwen3 8b | Haiku 5.5 | Semanas perfeitas: qwen3 8b | Haiku 5.5 |
|---|---:|---:|---:|---:|---:|---:|
| `simple` | 2 | 6 | 43 | 34 | 0 | 0 |
| `chain` | 8 | 21 | 7 | 8 | 0 | 0 |
| `plan` | 10 | 23 | 8 | 12 | 1 | 0 |
| **`formalize`** | **23** | **36** | 23 | 15 | **3** | **8** |

| Versão | Chamadas por semana: qwen3 8b | Haiku 5.5 | Segundos por semana: qwen3 8b | Haiku 5.5 | US$ por 1.000 semanas (Haiku) |
|---|---:|---:|---:|---:|---:|
| `simple` | 1 | 1 | 15 | 3 | 0,29 |
| `chain` | 2 | 2 | 66 | 5 | 0,75 |
| `plan` | 5 | 4,3 | 122 | 8 | 1,65 |
| `formalize` | 1 | 1 | 43 | 3 | 0,41 |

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
