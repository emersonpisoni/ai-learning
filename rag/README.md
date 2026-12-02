# Estudo de RAG (Retrieval-Augmented Generation)

RAG feito **do zero**, sem LangChain e sem banco vetorial, para enxergar cada peça.
Tudo roda local, com Ollama.

A base de conhecimento é uma empresa **fictícia**, a Ventura Bikes (`documents/`). Ela é inventada
de propósito: o LLM não tem como saber esses fatos, então qualquer resposta certa veio do RAG.

## O que é RAG, em uma frase

> Antes de perguntar ao LLM, **busque** os trechos relevantes dos seus documentos e **cole no prompt**.

LLMs não sabem nada sobre os seus dados e, quando não sabem, inventam. RAG resolve isso sem
treinar o modelo: só muda o que vai no prompt.

```
OFFLINE (build_index.py)                      ONLINE (ask.py)
documentos ─► chunks ─► embeddings ─► índice  pergunta ─► embedding ─► busca top-k no índice
                                                                          │
                                                       prompt = instruções + trechos + pergunta
                                                                          │
                                                                    LLM ─► resposta com fontes
```

## Conceitos

| Conceito | O que é | Onde está no código |
|---|---|---|
| **Chunking** | Dividir documentos em pedaços. Pequenos demais perdem contexto; grandes demais diluem o assunto e gastam tokens. | `chunking.py` |
| **Embedding** | Transformar texto em um vetor de números (aqui são 1024) em que textos de significado parecido ficam próximos. | `ollama_client.py` → `embed` |
| **Similaridade de cosseno** | Mede o ângulo entre dois vetores (1 = mesmo sentido). Com vetores normalizados, é só um produto escalar. | `vector_index.py` → `search` |
| **Top-k** | Quantos trechos mandar ao LLM. | `config.py` → `TOP_K` |
| **Grounding** | Instruir o LLM a responder *só* com base nos trechos, citar fontes e admitir quando não sabe. | `rag.py` → `SYSTEM_PROMPT` |
| **Avaliação** | Medir a busca e a resposta **separadamente**, para saber onde está o erro. | `evaluate.py` |

## Como rodar

Pré-requisitos: [uv](https://docs.astral.sh/uv/) e Ollama rodando (`ollama serve`) com os modelos:

```bash
ollama pull bge-m3      # embeddings (multilíngue, bom em português)
ollama pull qwen3:8b    # LLM que gera as respostas
```

```bash
cd rag
uv sync                                                        # instala numpy e requests
uv run build_index.py                                          # cria o índice em index/
uv run ask.py "Qual a garantia da bateria?"                    # pergunta direta
uv run ask.py "Qual a garantia da bateria?" --context          # mostra os chunks recuperados
uv run ask.py                                                  # modo interativo
uv run compare.py "Qual a multa para cancelar a assinatura?"   # sem RAG vs com RAG
uv run evaluate.py --retrieval-only                            # métricas de busca (1s)
uv run evaluate.py                                             # busca + respostas (~2 min)
```

## Métricas

- **Hit@k**: em quantas perguntas o documento certo apareceu entre os k trechos recuperados.
- **MRR** (Mean Reciprocal Rank): média de `1/posição` do primeiro acerto. 1.0 significa que ele veio sempre em 1º.
- **Respostas corretas**: a resposta contém os fatos esperados (`eval_questions.json`).
  Inclui 2 perguntas **sem** resposta nos documentos: o certo é o modelo dizer que não encontrou.

## Resultados obtidos (diário de experimentos)

| Chunking | Tamanho | Top-k | Hit@k | MRR | Respostas |
|---|---|---|---|---|---|
| parágrafos + título/seção | 500 | 4 | 100% | 0.978 | **100%** |
| parágrafos + título/seção | 500 | 1 | 96% | 0.957 | 92% |
| fixo (janela de caracteres) | 200 | 1 | 96% | 0.957 | 72% |
| *sem RAG* | – | – | – | – | inventou "R$ 19,90" para o plano Trilha (o certo é R$ 459) |

**Lições até aqui:**
1. **Sem RAG o modelo alucina com confiança.** Rode `compare.py` e veja.
2. **A métrica de busca pode enganar.** Com chunks fixos de 200 caracteres, a busca achou o
   *documento* certo em 96% das vezes, mas as respostas caíram para 72%. O chunk certo vinha
   cortado no meio do fato (ex.: "Bateria: 2 anos ou 800 ciclos" partido ao meio). Avaliar só
   no nível do documento não basta: é preciso avaliar também a resposta final.
3. **Prefixar o chunk com título e seção** (`[Política de Garantia > Prazos de garantia]`)
   dá contexto ao embedding. A linha "- Motor: 2 anos." sozinha não diz que o assunto é garantia.
4. **Mais top-k ajuda até certo ponto**: dá mais chance de achar o trecho certo, mas o prompt
   fica maior, mais lento e com mais ruído.

## Exercícios (em ordem)

1. **Brinque com o `--context`.** Faça perguntas e olhe as similaridades. Qual a menor
   similaridade de um trecho útil? E a de um trecho irrelevante?
2. **Quebre o chunking.** Em `config.py`, use `CHUNKING_STRATEGY = "fixed"` com tamanhos 100, 300
   e 1000. Rode `build_index.py` + `evaluate.py` e anote na tabela acima.
3. **Tire o grounding.** Remova de `SYSTEM_PROMPT` a frase "Se a resposta não estiver nos trechos...".
   O que acontece com as perguntas sobre patinete e salário do CEO?
4. **Perguntas difíceis.** Adicione ao `eval_questions.json` perguntas que exigem juntar
   **dois documentos** (ex.: "Quanto custa por ano assinar a bike de 750 W?" → catálogo + assinatura).
   O RAG simples dá conta?
5. **Limiar de similaridade.** Faça `search` descartar trechos abaixo de um valor mínimo.
   Se nada passar, responda "não sei" sem nem chamar o LLM.
6. **Troque o embedding.** Teste `ollama pull nomic-embed-text` (só inglês) e compare o MRR com o bge-m3.
7. **Busca híbrida.** Implemente BM25 (busca por palavra-chave) e combine com a vetorial.
   Ajuda em perguntas com termos exatos, como "Pampa" ou "Ventura Volt".
8. **Re-ranking.** Recupere top-10 e peça ao LLM (ou a um modelo reranker) para reordenar e ficar com o top-3.
9. **Seus documentos.** Troque `documents/` por suas próprias notas, PDFs (convertidos para texto) ou docs de um projeto.

## Próximos passos depois deste estudo

- Banco vetorial de verdade (Chroma, pgvector) quando os vetores não couberem mais em memória.
- Avaliação com LLM-as-judge (fidelidade ao contexto, relevância) em vez de "contém a string".
- Chunking semântico e técnicas como HyDE e query rewriting.
