// Tudo que os modelos leem: instruções, dados formatados e schemas de resposta.
import { DEFAULT_MAX_GAMES } from "./config.js";
import { BOTH, LEFT, RIGHT } from "./rules.js";

const RULES = `Regras dos jogos de padel:
- Cada jogo tem 4 jogadores diferentes, em duas duplas (pairA e pairB).
- Em cada dupla, "left" joga na esquerda e "right" joga na direita. Quem é "ambos" pode jogar em qualquer lado.
- Um jogador só joga em horários em que está disponível, e em um só jogo por horário.
- Ninguém passa do seu limite de jogos na semana.
- Não pode haver mais jogos em um horário do que quadras livres.
Objetivo: montar o MAIOR número de jogos possível sem quebrar nenhuma regra.`;

const READING = `Como ler as mensagens:
- Só joga quem diz que pode jogar. Ignore mensagens de outros assuntos e quem diz que não vai jogar.
- Um horário só serve se a pessoa puder ficar o jogo inteiro.
- Se a pessoa mudar de ideia depois, vale a última mensagem.
- Quem não falar em limite joga no máximo ${DEFAULT_MAX_GAMES} vezes na semana.`;

const formatSlots = (slots) =>
  "Horários:\n" + slots.map((s) => `- ${s.id}: ${s.label}, ${s.courts} quadra(s)`).join("\n");
const formatChat = (messages) =>
  "Mensagens do grupo, em ordem:\n" + messages.map((m) => `${m.from}: ${m.text}`).join("\n");
const formatPlayers = (players) =>
  "Jogadores:\n" + players.map((p) =>
    `- ${p.name}: lado ${p.side}; pode em ${p.slots.join(", ") || "nenhum horário"}; máximo ${p.maxGames} jogo(s)`).join("\n");

// JSON compacto: a indentação gastava um terço da resposta, e tempo local é token gerado.
const FORMAT = "Responda só com JSON compacto, em uma única linha, sem espaços nem quebras de linha.";
const chat = (system, user) =>
  [{ role: "system", content: `${system}\n\n${FORMAT}` }, { role: "user", content: user }];

/** Versão simples: mensagens entram, jogos saem. */
export const simplePrompt = (week) =>
  chat(`Você organiza os jogos de padel de um grupo.\n\n${READING}\n\n${RULES}`,
    `${formatSlots(week.slots)}\n\n${formatChat(week.messages)}`);

/** Só leitura: mensagens entram, dados de cada jogador saem. */
export const extractPrompt = (week) =>
  chat(`Você lê as mensagens de um grupo de padel e anota os dados de quem quer jogar. Não monte jogos.\n\n${READING}\n\n` +
    `Para cada jogador, anote o lado (${LEFT}, ${RIGHT} ou ${BOTH}), todos os horários em que pode jogar e o limite de jogos.`,
    `${formatSlots(week.slots)}\n\n${formatChat(week.messages)}`);

/** Só montagem: dados já organizados entram, jogos saem. */
export const assemblePrompt = (players, slots) =>
  chat(`Você organiza os jogos de padel de um grupo.\n\n${RULES}`, `${formatSlots(slots)}\n\n${formatPlayers(players)}`);

export const fixPrompt = (errors) =>
  `O plano tem erros:\n${errors.map((e) => `- ${e}`).join("\n")}\n\n` +
  "Corrija e devolva o plano completo da semana. Mantenha os jogos corretos. Remova um jogo se não houver como corrigi-lo.";

const object = (properties) =>
  ({ type: "object", properties, required: Object.keys(properties), additionalProperties: false });
const authors = (week) => [...new Set(week.messages.map((m) => m.from))];

export function gamesSchema(week) {
  const name = { type: "string", enum: authors(week) };
  const pair = object({ left: name, right: name });
  const slot = { type: "string", enum: week.slots.map((s) => s.id) };
  const maxItems = week.slots.reduce((total, s) => total + s.courts, 0);
  return object({ games: { type: "array", maxItems, items: object({ slot, pairA: pair, pairB: pair }) } });
}

export const playersSchema = (week) => object({
  players: {
    type: "array", maxItems: authors(week).length,
    items: object({
      name: { type: "string", enum: authors(week) },
      side: { type: "string", enum: [LEFT, RIGHT, BOTH] },
      slots: { type: "array", maxItems: week.slots.length, items: { type: "string", enum: week.slots.map((s) => s.id) } },
      maxGames: { type: "integer", minimum: 1, maximum: DEFAULT_MAX_GAMES },
    }),
  },
});
