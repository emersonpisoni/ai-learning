# Estudo: o melhor modelo nem sempre é a melhor escolha

> **Pergunta:** o Claude Opus é o modelo mais capaz, mas vale a pena usá-lo para tudo?
>
> **Resposta curta:** não. Em 4 de 5 tarefas, o **Haiku acertou o mesmo que o Opus (100%)
> custando 41 vezes menos**. Na classificação, um **modelo local de graça (qwen3 8b) também
> acertou 100%**. Um roteador que manda cada tarefa ao modelo mais barato capaz de resolvê-la
> **acertou mais que o Opus sozinho (96% contra 93%) e custou 99% menos**.

A ideia central: **cada tarefa tem um nível mínimo de capacidade**. Abaixo dele, o modelo erra;
acima dele, um modelo mais caro não acerta mais, só custa mais. A pergunta certa não é "qual é o
melhor modelo?", e sim **"qual é o modelo mais barato que dá conta desta tarefa?"**

---

## Resultados

### Taxa de acerto

| Tarefa | qwen3 1.7b (local) | qwen3 8b (local) | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
|---|---:|---:|---:|---:|---:|
| Classificação de tickets | 67% | **100%** | 100% | 100% | 100% |
| Extração para JSON | 60% | 90% | **100%** | 100% | 100% |
| Código Python | 36% | 73% | **100%** | 100% | 100% |
| Raciocínio com vários passos | 50% | 92% | **100%** | 100% | 100% |
| Resumo em até 50 palavras | 33% | **67%** | 0% | 0% | 33% |

### Custo por 1.000 tarefas (US$)

| Tarefa | Haiku | Sonnet | Opus |
|---|---:|---:|---:|
| Classificação | 0,02 | 0,37 | 0,99 |
| Extração | 0,09 | 1,16 | 3,07 |
| Código | 0,13 | 2,83 | 7,09 |
| Raciocínio | 0,20 | 2,13 | 6,68 |
| **Total (4 tarefas)** | **0,43** | **6,48** | **17,83** |
| Em relação ao Haiku | 1× | 15× | **41×** |
| Resumo | 0,11 | 2,04 | 26,89 |

Os modelos locais custam US$ 0. O custo deles aparece como tempo e hardware.

### Tempo médio por resposta e tokens de saída

| Tarefa | qwen3 1.7b | qwen3 8b | Haiku | Sonnet | Opus |
|---|---:|---:|---:|---:|---:|
| Classificação | 0,2 s · 3 tok | 0,8 s · 3 tok | 0,8 s · 5 tok | 0,9 s · 5 tok | 0,9 s · 18 tok |
| Extração | 1,1 s · 43 tok | 4,0 s · 48 tok | 1,3 s · 123 tok | 1,0 s · 61 tok | 1,5 s · 99 tok |
| Resumo | 1,7 s · 83 tok | 7,3 s · 84 tok | 1,2 s · 160 tok | 1,6 s · 150 tok | **10,4 s · 1.291 tok** |
| Código | 3,0 s · 171 tok | 11,0 s · 142 tok | 1,4 s · 228 tok | 1,9 s · 253 tok | 3,1 s · 325 tok |
| Raciocínio | 4,4 s · 230 tok | **47,3 s** · 607 tok | 2,0 s · 358 tok | 1,7 s · 177 tok | 3,0 s · 298 tok |

Os locais rodaram num Mac com chip Apple Silicon. O tempo deles depende do hardware.

### Roteador

O roteador escolhe, para cada tarefa, o modelo mais barato que acerta no máximo 5 pontos a menos
que o melhor (`report.py` → `route()`).

| Tarefa | Só modelos Claude | Claude + locais |
|---|---|---|
| Classificação | Haiku | **qwen3 8b** (local) |
| Extração | Haiku | Haiku |
| Código | Haiku | Haiku |
| Raciocínio | Haiku | Haiku |
| Resumo | Opus | **qwen3 8b** (local) |

| Estratégia | Acerto | Custo das 54 tarefas | Economia |
|---|---:|---:|---:|
| Sempre Opus | 93% | US$ 0,365 | — |
| Roteado, só Claude | 93% | US$ 0,166 | 54% |
| **Roteado, Claude + locais** | **96%** | **US$ 0,005** | **99%** |

O roteador com modelos locais **acertou mais que o Opus sozinho**. O qwen3 8b foi o modelo que
melhor respeitou o limite de palavras do resumo. Repare que o custo zero do local esconde outro
custo: tempo e hardware próprios.

---

## O que os números mostram

1. **Pagar mais não aumentou o acerto.** Em classificação, extração, código e raciocínio, Haiku,
   Sonnet e Opus acertaram todos os casos. Usar sempre o Opus seria pagar 41 vezes mais pelo
   mesmo resultado.
2. **Existe um nível mínimo de capacidade, e ele muda de tarefa para tarefa.**
   - **O qwen3 1.7b fica abaixo do nível em todas as tarefas.** É de graça e rápido, mas errou
     de 33% a 64% dos casos. Um modelo barato que erra não é barato.
   - **O qwen3 8b passa do nível na classificação**, com 100%, de graça e em 0,8 s.
   - **No código e no raciocínio, o 8b fica abaixo do nível.** Errou a calculadora de expressões
     e a ordenação topológica, e no raciocínio levou 47 s por resposta, contra 2 s do Haiku.
     Nesses casos, o custo dele deixa de ser dinheiro e passa a ser tempo.
3. **O modelo mais caro pode gastar muito mais tokens sem necessidade.** No resumo, o Opus "pensou"
   antes de responder: usou 8 vezes mais tokens que o Haiku, ficou cerca de 250 vezes mais caro e
   10 vezes mais lento. Esses tokens de raciocínio também são cobrados.
4. **Modelos maiores não seguem melhor instruções simples.** Os três modelos Claude mantiveram os
   fatos dos resumos, mas passaram do limite de 50 palavras (o Opus por pouco, com 51–53; o Haiku
   por muito, com até 73). O qwen3 respeitou o limite com mais frequência.

## O que aprendi

- **Comece pelo modelo barato e só suba se a métrica pedir.**
- **Meça o custo por resposta certa**, não o custo por chamada.
- **Antes de culpar o modelo, confira o teste.** Quatro "erros" eram falhas dos meus testes, não
  dos modelos:
  - **um prompt ambíguo:** "números sem unidade" fez o modelo responder "2" em vez de "Ana";
  - **sinônimos que o corretor não reconhecia:** "alemã" e "PostgreSQL 12 ao 16";
  - **um campo sem definição clara:** qual "data" extrair.

  Corrigi o prompt ou o corretor e reavaliei as respostas salvas com `--regrade`, sem pagar de novo.

## Limitações

- **Amostra pequena.** São 54 casos por modelo, e um caso a mais ou a menos em 10 muda o acerto
  em 10 pontos. Os números mostram uma tendência, não uma verdade estatística.
- **As tarefas foram fáceis demais para separar o Haiku do Opus.** Para encontrar onde o Opus se
  paga, o próximo passo é usar problemas mais difíceis: código com várias funções, raciocínio
  longo, ambiguidade.
- **Textos fictícios e em português.** Com dados reais, o resultado pode ser outro.
- **O qwen3 4b ainda não está nos resultados.** A rodada dele está em andamento. Os modelos
  pequenos às vezes entram em loop, repetindo texto até o limite de 4.096 tokens, o que deixa a
  rodada lenta.
- O estudo inteiro custou menos de US$ 1 na API.

---

## Como o estudo funciona

```
5 tarefas  ×  6 modelos  →  corretor automático  →  acerto · tempo · custo  →  roteador
```

### Tarefas

Todas têm correção automática e objetiva:

| Tarefa | Casos | Como é corrigida | Arquivo |
|---|---:|---|---|
| Classificação de tickets (bug, dúvida, sugestão, cobrança) | 15 | a resposta precisa citar exatamente uma categoria, e ser a certa | `tasks/classification.json` |
| Extração para JSON (cliente, valor, data, cidade) | 10 | compara campo a campo, sem diferenciar maiúsculas e acentos | `tasks/extraction.json` |
| Resumo em até 50 palavras | 6 | todos os fatos-chave presentes (aceita sinônimos) **e** até 50 palavras | `tasks/summary.json` |
| Código Python | 11 | roda testes unitários em outro processo, com tempo limite | `tasks/code.json` |
| Raciocínio com vários passos | 12 | compara a linha `RESPOSTA:` com o valor exato | `tasks/reasoning.json` |

Os casos foram escritos com armadilhas:
- **Extração:** "3 bicicletas a R$ 1.200 cada" (é preciso calcular o total) e "ontem" (é preciso calcular a data).
- **Classificação:** ironia, como em "adorei pagar e o desconto não veio".
- **Raciocínio:** problemas clássicos que enganam a intuição.

### Modelos

| Modelo | Onde roda | Preço (US$ por 1M tokens, entrada / saída) |
|---|---|---|
| qwen3 1.7b, 4b e 8b | local (Ollama) | 0 |
| Claude Haiku 5.5 | API | 0,10 / 0,50 |
| Claude Sonnet 5.5 | API | 2,00 / 10,00 |
| Claude Opus 5.5 | API | 4,00 / 20,00 |

### Condições iguais para todos

- **O mesmo prompt** para todos os modelos.
- **Locais sem "thinking"**, com temperatura 0 e limite de 4.096 tokens de saída.
- **Claude com o mesmo esforço** (`CLAUDE_EFFORT = "medium"` em `config.py`).
- **Sem *fallback*:** a resposta precisa vir do modelo que está sendo medido.

### Código

| Arquivo | Papel |
|---|---|
| `config.py` | modelos, preços e esforço |
| `providers.py` | `complete()`: uma função para Ollama e Claude, com o mesmo formato de resposta |
| `graders.py` | um corretor por tarefa; o de código executa a função contra os testes |
| `run.py` | roda e salva cada resposta em `results/<modelo>.jsonl`; casos já feitos são pulados |
| `report.py` | tabelas por tarefa, custo por acerto, roteador e `results/summary.json` |

## Como rodar

```bash
uv run run.py qwen3-1.7b qwen3-4b qwen3-8b                # locais (Ollama com os modelos baixados)
export ANTHROPIC_API_KEY=...                               # chave criada em console.anthropic.com
uv run run.py haiku-5.5 sonnet-5.5 opus-5.5                # Claude (custa centavos)
uv run report.py                                           # todos os modelos com resultado
uv run report.py qwen3-1.7b haiku-5.5 sonnet-5.5 opus-5.5  # só alguns
```

| Opção | O que faz |
|---|---|
| `--rerun <modelo>` | refaz tudo do zero |
| `--regrade` | corrige de novo as respostas salvas, sem chamar o modelo (para quando o corretor muda) |

O código gerado pelos modelos roda na sua máquina, em outro processo e com tempo limite de 10 s.
