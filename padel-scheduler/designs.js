// As quatro versões. Todas recebem a semana (sem o gabarito) e devolvem os jogos.
//
//             quem lê as mensagens?   quem monta os jogos?   e se der errado?
// simple      LLM (tudo de uma vez)   LLM                    nada confere
// chain       LLM                     LLM                    código descarta o jogo errado
// plan        LLM                     LLM                    código explica o erro, LLM refaz
// formalize   LLM                     solver                 o solver não erra a montagem
import { MAX_PLANS } from "./config.js";
import { askJson } from "./llm.js";
import { assemblePrompt, extractPrompt, fixPrompt, gamesSchema, playersSchema, simplePrompt } from "./prompts.js";
import { checkGames } from "./rules.js";
import { solve } from "./solver.js";

/** Leitura comum a chain, plan e formalize: a comparação entre elas fica só na montagem. */
async function extractPlayers(week, usage) {
  const reply = await askJson(extractPrompt(week), playersSchema(week), usage);
  // Portão 1: um registro por pessoa, sem horário repetido, e só quem tem algum horário.
  const byName = new Map((reply?.players ?? []).map((p) => [p.name, { ...p, slots: [...new Set(p.slots)] }]));
  return [...byName.values()].filter((p) => p.slots.length);
}

async function simple(week, usage) {
  const reply = await askJson(simplePrompt(week), gamesSchema(week), usage);
  return { games: reply?.games ?? [] };
}

async function chain(week, usage) {
  const players = await extractPlayers(week, usage);
  const reply = await askJson(assemblePrompt(players, week.slots), gamesSchema(week), usage);
  // Portão 2: só passam os jogos que respeitam o que foi lido.
  const { valid } = checkGames(reply?.games ?? [], players, week.slots);
  return { games: valid, players };
}

async function plan(week, usage) {
  const players = await extractPlayers(week, usage);
  const messages = assemblePrompt(players, week.slots);
  let best = [];
  let plans = 0;
  while (plans < MAX_PLANS) {
    plans += 1;
    const reply = await askJson(messages, gamesSchema(week), usage);
    const games = reply?.games ?? [];
    const { valid, errors } = checkGames(games, players, week.slots);
    if (valid.length > best.length) best = valid;
    if (reply && !errors.length) break;
    messages.push({ role: "assistant", content: JSON.stringify({ games }) },
      { role: "user", content: fixPrompt(reply ? errors : ["a resposta veio incompleta"]) });
  }
  return { games: best, players, plans };
}

async function formalize(week, usage) {
  const players = await extractPlayers(week, usage);
  return { games: solve(players, week.slots), players };
}

export const DESIGNS = { simple, chain, plan, formalize };
