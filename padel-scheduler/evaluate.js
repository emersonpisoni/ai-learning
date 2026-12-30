// Roda as versões em todas as semanas e compara com o gabarito.
// Uso: [MODEL=haiku-5.5] node evaluate.js [filtro de semana, ex.: easy]
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { MODEL, MODEL_KEY, RESULTS_DIR, WEEKS_FILE } from "./config.js";
import { DESIGNS } from "./designs.js";
import { newUsage } from "./llm.js";
import { checkGames } from "./rules.js";

/** Quantas pessoas foram lidas exatamente como no gabarito (inclui não inventar jogador). */
function readingScore(players, truth) {
  const key = (p) => `${p.name}|${p.side}|${p.maxGames}|${[...p.slots].sort()}`;
  const expected = new Set(truth.map(key));
  const right = players.filter((p) => expected.has(key(p))).length;
  const invented = players.filter((p) => !truth.some((t) => t.name === p.name)).length;
  return { right, total: truth.length, invented };
}

const filter = process.argv[2] ?? "";
const weeks = JSON.parse(readFileSync(WEEKS_FILE, "utf8")).filter((w) => w.id.includes(filter));

async function evaluateWeek({ truth, bestGames, greedyGames, ...week }) { // o gabarito não chega às versões
  const rows = [];
  for (const [design, run] of Object.entries(DESIGNS)) {
    const usage = newUsage();
    const result = await run(week, usage);
    const { valid, errors } = checkGames(result.games, truth, week.slots);
    rows.push({
      week: week.id, level: week.level, design, proposed: result.games.length, valid: valid.length,
      bestGames, perfect: !errors.length && valid.length === bestGames, errors,
      reading: result.players && readingScore(result.players, truth), plans: result.plans,
      ...usage, games: result.games, players: result.players,
    });
    console.log(`${week.id.padEnd(9)} ${design.padEnd(10)} propostos=${result.games.length} válidos=${valid.length}` +
      ` máximo=${bestGames} chamadas=${usage.calls} ${usage.seconds.toFixed(0)}s`);
  }
  return rows;
}

const rows = [];
for (let i = 0; i < weeks.length; i += MODEL.parallelWeeks) {
  rows.push(...(await Promise.all(weeks.slice(i, i + MODEL.parallelWeeks).map(evaluateWeek))).flat());
}

const sum = (list, get) => list.reduce((total, r) => total + get(r), 0);
const summarize = (list) => ({
  "semanas perfeitas": `${list.filter((r) => r.perfect).length}/${list.length}`,
  "jogos válidos / máximo": `${sum(list, (r) => r.valid)}/${sum(list, (r) => r.bestGames)}`,
  "jogos errados": sum(list, (r) => r.proposed - r.valid),
  "chamadas/semana": +(sum(list, (r) => r.calls) / list.length).toFixed(1),
  "tokens/semana": Math.round(sum(list, (r) => r.tokens) / list.length),
  "US$/1.000 semanas": +(1000 * sum(list, (r) => r.usd) / list.length).toFixed(2),
  "s/semana": Math.round(sum(list, (r) => r.seconds) / list.length),
});
for (const level of ["todas", ...new Set(rows.map((r) => r.level))]) {
  console.log(`\n${level} (${MODEL_KEY})`);
  console.table(Object.fromEntries(Object.keys(DESIGNS).map((design) =>
    [design, summarize(rows.filter((r) => r.design === design && (level === "todas" || r.level === level)))])));
}
const read = rows.filter((r) => r.design === "formalize").map((r) => r.reading);
console.log(`Leitura: ${sum(read, (r) => r.right)}/${sum(read, (r) => r.total)} jogadores certos, ${sum(read, (r) => r.invented)} inventados`);

if (!filter) {
  mkdirSync(RESULTS_DIR, { recursive: true });
  writeFileSync(new URL(`${MODEL_KEY}.json`, RESULTS_DIR), JSON.stringify(rows, null, 2) + "\n");
}
