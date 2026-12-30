// Gera as semanas de teste: as mensagens do grupo E o gabarito de cada jogador.
// Cada frase nasce junto com os horários que ela significa, então o gabarito é
// exato. A semente é fixa: rodar de novo gera as mesmas semanas.
import { mkdirSync, writeFileSync } from "node:fs";
import { DEFAULT_MAX_GAMES, WEEKS_FILE } from "./config.js";
import { BOTH, LEFT, RIGHT, canPlaySide, checkGames, lineup } from "./rules.js";
import { solve } from "./solver.js";

const DAYS = {
  ter: { name: "terça", times: [["19:00", "20:30"], ["20:30", "22:00"]], after: "20h", until: "20h30" },
  qui: { name: "quinta", times: [["19:00", "20:30"], ["20:30", "22:00"]], after: "20h", until: "20h30" },
  sab: { name: "sábado", times: [["09:00", "10:30"], ["10:30", "12:00"]], after: "10h", until: "10h30" },
};
const NAMES = ["Ana", "Bruno", "Caio", "Duda", "Edu", "Fábio", "Gabi", "Heitor", "Íris",
  "João", "Karen", "Léo", "Marina", "Nando", "Olívia", "Paulo", "Rafa", "Sofia"];
const SIDE_TEXTS = {
  [LEFT]: ["Jogo na esquerda.", "Sou esquerda.", "Meu lado é o esquerdo."],
  [RIGHT]: ["Jogo na direita.", "Sou direita.", "Meu lado é o direito."],
  [BOTH]: ["Faço os dois lados.", "Tanto faz o lado.", "Jogo na direita ou na esquerda."],
};
const NOISE = ["Alguém tem overgrip sobrando?", "Essa semana não vou conseguir jogar, gente.",
  "Quem ficou com a minha garrafinha no último jogo?",
  "Tô com dor no cotovelo, volto só no mês que vem.", "Viram a final do torneio ontem?"];

const WEEKS_PER_LEVEL = 5;
const LEVELS = {
  easy: { days: ["ter", "qui"], courts: [1], players: 6, noise: 1, changes: 0, minGames: 1 },
  medium: { days: ["ter", "qui", "sab"], courts: [1], players: 10, noise: 2, changes: 1, minGames: 3 },
  hard: { days: ["ter", "qui", "sab"], courts: [1, 2], players: 14, noise: 3, changes: 3, minGames: 5 },
};

// Sorteio com semente (mulberry32), porque Math.random não permite repetir.
let seed = 42;
function random() {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
const pick = (list) => list[Math.floor(random() * list.length)];
function shuffle(list) {
  const copy = [...list];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

const slotIds = (day) => DAYS[day].times.map(([start]) => `${day}-${start}`);
const dayOf = (slotId) => slotId.slice(0, 3);
const capitalize = (text) => text[0].toUpperCase() + text.slice(1);

/** Uma frase de disponibilidade e os horários que ela significa. */
function availability(days) {
  const all = days.flatMap(slotIds);
  const [a, b] = shuffle(days);
  const [first, second] = slotIds(a);
  const dayA = DAYS[a].name;
  const [text, slots] = pick([
    ["Posso qualquer dia, em qualquer horário.", all],
    [`Posso qualquer dia, menos ${dayA}.`, all.filter((id) => dayOf(id) !== a)],
    [`Só consigo ${dayA}, em qualquer horário.`, [first, second]],
    [`Só posso ${dayA}, e só a partir das ${DAYS[a].after}.`, [second]],
    [`Só posso ${dayA}, e preciso sair até ${DAYS[a].until}.`, [first]],
    [`${capitalize(dayA)} só a partir das ${DAYS[a].after}; ${DAYS[b].name}, em qualquer horário. Outros dias não.`,
      [second, ...slotIds(b)]],
    [`Posso todos os horários, menos ${dayA} às ${first.slice(4)}.`, all.filter((id) => id !== first)],
  ]);
  return { text, slots: all.filter((id) => slots.includes(id)) };
}

function makeWeek(level) {
  const spec = LEVELS[level];
  const slots = spec.days.flatMap((day) =>
    DAYS[day].times.map(([start, end]) => ({
      id: `${day}-${start}`, label: `${DAYS[day].name}, das ${start} às ${end}`, courts: pick(spec.courts),
    })));
  const names = shuffle(NAMES).slice(0, spec.players + spec.noise);
  const truth = [];
  let messages = [];

  for (const name of names.slice(0, spec.players)) {
    const free = availability(spec.days);
    const side = pick([LEFT, LEFT, RIGHT, RIGHT, BOTH]);
    const maxGames = random() < 0.25 ? 1 : DEFAULT_MAX_GAMES;
    const parts = shuffle([free.text, pick(SIDE_TEXTS[side])]);
    if (maxGames === 1) parts.push("Só um jogo essa semana, por favor.");
    truth.push({ name, side, slots: free.slots, maxGames });
    messages.push({ from: name, text: parts.join(" ") });
  }
  for (const name of names.slice(spec.players)) messages.push({ from: name, text: pick(NOISE) });
  messages = shuffle(messages);

  // Mudanças de ideia vêm no fim do chat e valem mais que a primeira mensagem.
  const changeable = truth.filter((p) => new Set(p.slots.map(dayOf)).size > 1);
  for (const player of shuffle(changeable).slice(0, spec.changes)) {
    const day = dayOf(pick(player.slots));
    player.slots = player.slots.filter((id) => dayOf(id) !== day);
    messages.push({ from: player.name, text: `Gente, mudou aqui: ${DAYS[day].name} não consigo mais.` });
  }
  return { level, slots, messages, truth };
}

/** Monta horário por horário, sempre com o primeiro que servir, sem pensar adiante. */
export function greedy(players, slots) {
  const games = [];
  const isIn = (name) => (g) => lineup(g).some((p) => p.name === name);
  for (const slot of slots) {
    for (let court = 0; court < slot.courts; court++) {
      const chosen = [];
      for (const side of [LEFT, RIGHT, LEFT, RIGHT]) {
        const player = players.find((p) =>
          p.slots.includes(slot.id) && canPlaySide(p, side) && !chosen.includes(p.name) &&
          !games.some((g) => g.slot === slot.id && isIn(p.name)(g)) &&
          games.filter(isIn(p.name)).length < p.maxGames);
        if (player) chosen.push(player.name);
        else break;
      }
      if (chosen.length === 4) {
        games.push({ slot: slot.id, pairA: { left: chosen[0], right: chosen[1] },
          pairB: { left: chosen[2], right: chosen[3] } });
      }
    }
  }
  return games;
}

function main() {
  const weeks = [];
  for (const [level, spec] of Object.entries(LEVELS)) {
    let kept = 0;
    while (kept < WEEKS_PER_LEVEL) {
      const week = makeWeek(level);
      const bestGames = solve(week.truth, week.slots).length;
      const greedyGames = greedy(week.truth, week.slots).length;
      // Média e difícil: só ficam semanas em que montar "na ordem" perde jogos.
      if (bestGames < spec.minGames || (level !== "easy" && greedyGames >= bestGames)) continue;
      kept++;
      weeks.push({ id: `${level}-${kept}`, ...week, bestGames, greedyGames });
    }
  }
  mkdirSync(new URL(".", WEEKS_FILE), { recursive: true });
  writeFileSync(WEEKS_FILE, JSON.stringify(weeks, null, 2) + "\n");
  console.table(weeks.map((w) => ({
    semana: w.id, jogadores: w.truth.length, "máximo de jogos": w.bestGames, "na ordem": w.greedyGames })));
}

if (import.meta.main) main();
