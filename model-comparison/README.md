# Estudo: o melhor modelo nem sempre é a melhor escolha

A pergunta não é "qual é o melhor modelo?", e sim **"qual é o modelo mais barato que atinge a
qualidade que esta tarefa precisa?"**

Cada tipo de tarefa tem um nível mínimo de capacidade. Acima dele, um modelo mais caro não acerta
mais, só custa mais. Este estudo mede onde fica esse nível em cinco tarefas.

## Desenho

**5 tarefas × 6 modelos**, todas com correção automática e objetiva:

| Tarefa | Casos | Como é corrigida | Arquivo |
|---|---|---|---|
| Classificação de tickets (4 categorias) | 15 | compara com o rótulo | `tasks/classification.json` |
| Extração para JSON (cliente, valor, data, cidade) | 10 | compara campo a campo | `tasks/extraction.json` |
| Resumo em até 50 palavras | 6 | todos os fatos-chave presentes + limite de palavras | `tasks/summary.json` |
| Código Python | 11 | roda testes unitários | `tasks/code.json` |
| Raciocínio com vários passos | 12 | compara com a resposta exata | `tasks/reasoning.json` |

| Modelo | Onde roda | Preço (US$ por 1M tokens, entrada / saída) |
|---|---|---|
| qwen3 1.7b, 4b e 8b | local (Ollama) | 0 (o custo é tempo e hardware) |
| Claude Haiku 5.5 | API | 0,10 / 0,50 |
| Claude Sonnet 5.5 | API | 2,00 / 10,00 |
| Claude Opus 5.5 | API | 4,00 / 20,00 |

**Métricas:**
- taxa de acerto;
- tempo de resposta;
- tokens de saída;
- custo por tarefa;
- **custo por resposta certa**, que é a métrica principal.

**Roteador:** para cada tarefa, escolhe o modelo mais barato que acerta no máximo 5 pontos a menos
que o melhor, e compara o custo com "usar sempre o Opus".

## Como rodar

```bash
uv run run.py qwen3-1.7b qwen3-4b qwen3-8b          # locais (precisa do Ollama com os modelos)
export ANTHROPIC_API_KEY=...                         # chave em console.anthropic.com
uv run run.py haiku-5.5 sonnet-5.5 opus-5.5          # Claude (custa centavos)
uv run report.py                                     # tabelas + results/summary.json
```

Os casos já respondidos ficam salvos em `results/<modelo>.jsonl` e não são repetidos. Com
`--rerun`, refaz do zero.

## Cuidados para os números serem justos

- **O corretor também erra.** Antes de comparar, confira os erros um por um. Na primeira rodada,
  três "erros" eram culpa do teste: um prompt ambíguo ("números sem unidade" fez o modelo responder
  "2" em vez de "Ana"), sinônimos que o corretor não reconhecia ("alemã") e um campo sem definição
  clara. Por isso existem soluções de referência que validam os testes.
- **Mesmas condições para todos:** mesmo prompt, os locais sem "thinking" e os Claude com o mesmo
  esforço (`CLAUDE_EFFORT` em `config.py`).
- **Sem fallback:** a resposta precisa vir do modelo que está sendo medido.
- **Amostra pequena:** são 54 casos. Uma diferença de 1 caso em 10 vale 10 pontos percentuais.
  Use os números como sinal, não como verdade absoluta.
- O código gerado pelos modelos roda na sua máquina, em outro processo e com tempo limite de 10 s.
