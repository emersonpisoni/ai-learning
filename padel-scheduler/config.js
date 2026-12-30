// Configurações do estudo. Mude aqui para fazer experimentos.
export const WEEKS_FILE = new URL("./data/weeks.json", import.meta.url);

// Quem não disser nada sobre limite joga no máximo isto por semana.
export const DEFAULT_MAX_GAMES = 2;

export const RESULTS_DIR = new URL("./results/", import.meta.url);
export const CACHE_DIR = new URL("./cache/", import.meta.url);

export const OLLAMA_URL = "http://localhost:11434";

// Preço em US$ por 1 milhão de tokens. Local custa US$ 0: o custo aparece como tempo.
// parallelWeeks: a API aguenta várias semanas ao mesmo tempo; a GPU local, uma por vez.
const MODELS = {
  "qwen3-8b": { provider: "ollama", id: "qwen3:8b", inputPrice: 0, outputPrice: 0, parallelWeeks: 1 },
  "haiku-5.5": { provider: "claude", id: "claude-haiku-5-5", inputPrice: 0.1, outputPrice: 0.5, parallelWeeks: 5 },
};
// Escolha pela linha de comando: MODEL=haiku-5.5 npm run eval
export const MODEL_KEY = process.env.MODEL ?? "qwen3-8b";
export const MODEL = MODELS[MODEL_KEY];
if (!MODEL) throw new Error(`Modelo desconhecido: ${MODEL_KEY}. Opções: ${Object.keys(MODELS).join(", ")}`);

// Plan and execute: quantos planos o modelo pode propor (o primeiro + as correções).
export const MAX_PLANS = 4;
