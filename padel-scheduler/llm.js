// Uma função para chamar qualquer modelo, local (Ollama) ou Claude (API da Anthropic).
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import Anthropic from "@anthropic-ai/sdk";
import { CACHE_DIR, MODEL, OLLAMA_URL } from "./config.js";

export const newUsage = () => ({ calls: 0, tokens: 0, seconds: 0, usd: 0, badReplies: 0 });

/**
 * Pede uma resposta em JSON que segue `schema` e soma o custo em `usage`.
 * Pedidos idênticos vêm do cache em disco, com o tempo e os tokens da chamada
 * original: cada versão paga por todas as chamadas que faz.
 */
export async function askJson(messages, schema, usage) {
  const { buildRequest, send } = PROVIDERS[MODEL.provider];
  const request = buildRequest(messages, schema);
  const key = createHash("sha256").update(JSON.stringify(request)).digest("hex").slice(0, 24);
  const file = new URL(`${key}.json`, CACHE_DIR);

  let reply;
  if (existsSync(file)) {
    reply = JSON.parse(readFileSync(file, "utf8"));
  } else {
    const start = performance.now();
    reply = await send(request);
    reply.seconds = (performance.now() - start) / 1000;
    mkdirSync(CACHE_DIR, { recursive: true });
    writeFileSync(file, JSON.stringify(reply));
  }

  usage.calls += 1;
  usage.tokens += reply.inputTokens + reply.outputTokens;
  usage.seconds += reply.seconds;
  usage.usd += (reply.inputTokens * MODEL.inputPrice + reply.outputTokens * MODEL.outputPrice) / 1e6;
  try {
    return JSON.parse(reply.content);
  } catch {
    usage.badReplies += 1; // resposta cortada ou recusada
    return null;
  }
}

// Ollama, sem SDK: assim você vê exatamente o que é enviado.
const ollama = {
  buildRequest: (messages, schema) => ({
    model: MODEL.id, messages, format: schema, stream: false,
    think: false, // sem "pensamento", igual para todos os modelos e versões
    options: { temperature: 0, seed: 0, num_ctx: 8192, num_predict: 3000 },
  }),
  async send(request) {
    const response = await fetch(`${OLLAMA_URL}/api/chat`, { method: "POST", body: JSON.stringify(request) });
    if (!response.ok) throw new Error(`Ollama respondeu ${response.status}: ${await response.text()}`);
    const body = await response.json();
    return {
      content: body.message.content, doneReason: body.done_reason,
      inputTokens: body.prompt_eval_count ?? 0, outputTokens: body.eval_count ?? 0,
    };
  },
};

// A API da Anthropic não aceita estes limites no schema. O verificador continua conferindo tudo.
const UNSUPPORTED = new Set(["maxItems", "minimum", "maximum"]);
const claudeSchema = (schema) => JSON.parse(JSON.stringify(schema, (key, value) => (UNSUPPORTED.has(key) ? undefined : value)));
let client;

const claude = {
  buildRequest: ([system, ...messages], schema) => ({
    model: MODEL.id, max_tokens: 3000, system: system.content, messages,
    thinking: { type: "disabled" },
    output_config: { effort: "medium", format: { type: "json_schema", schema: claudeSchema(schema) } },
  }),
  async send(request) {
    client ??= new Anthropic(); // lê ANTHROPIC_API_KEY do ambiente
    const response = await client.messages.create(request);
    return {
      content: response.content.filter((block) => block.type === "text").map((block) => block.text).join(""),
      doneReason: response.stop_reason,
      inputTokens: response.usage.input_tokens, outputTokens: response.usage.output_tokens,
    };
  },
};

const PROVIDERS = { ollama, claude };
