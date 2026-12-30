import assert from "node:assert/strict";
import { test } from "node:test";
import { readFileSync } from "node:fs";
import { WEEKS_FILE } from "./config.js";
import { checkGames } from "./rules.js";
import { solve } from "./solver.js";

const slots = [{ id: "ter-19:00", label: "", courts: 1 }, { id: "qui-19:00", label: "", courts: 1 }];
const player = (name, side, over = {}) => ({ name, side, slots: ["ter-19:00", "qui-19:00"], maxGames: 2, ...over });
const base = () => [player("A", "esquerda"), player("B", "direita"), player("C", "ambos"), player("D", "direita")];
const game = (over = {}) => ({ slot: "ter-19:00", pairA: { left: "A", right: "B" }, pairB: { left: "C", right: "D" }, ...over });
const errorsOf = (games, players = base()) => checkGames(games, players, slots).errors.join(" ");

test("aceita um jogo correto", () => assert.equal(errorsOf([game()]), ""));
test("acusa lado errado", () =>
  assert.match(errorsOf([game({ pairA: { left: "B", right: "A" } })]), /B joga na direita, não na esquerda/));
test("acusa horário indisponível", () => {
  const players = base();
  players[0].slots = ["qui-19:00"];
  assert.match(errorsOf([game()], players), /A não pode em ter-19:00/);
});
test("acusa jogador repetido e desconhecido", () => {
  assert.match(errorsOf([game({ pairB: { left: "A", right: "D" } })]), /A aparece mais de uma vez/);
  assert.match(errorsOf([game({ pairB: { left: "Z", right: "D" } })]), /Z não está entre/);
});
test("acusa falta de quadra", () => assert.match(errorsOf([game(), game()]), /só tem 1 quadra/));
test("acusa limite semanal", () => {
  const players = base();
  players[3].maxGames = 1;
  assert.match(errorsOf([game(), game({ slot: "qui-19:00" })], players), /D passa do limite de 1/);
});

// Máximo por força bruta, sem usar o solver: tenta todos os jogos possíveis.
function bruteForce(players, slots) {
  const courts = slots.flatMap((s) => Array(s.courts).fill(s.id));
  const can = (p, side) => p.side === side || p.side === "ambos";
  const pairs = (list) => list.flatMap((a, i) => list.slice(i + 1).map((b) => [a, b]));
  const seen = new Map();
  const search = (i, left, busy) => {
    if (i === courts.length) return 0;
    const current = courts[i] === courts[i - 1] ? busy : new Set();
    const key = `${i}|${left}|${[...current].sort()}`;
    if (seen.has(key)) return seen.get(key);
    let best = search(i + 1, left, current);
    const free = players.map((p, n) => n).filter((n) =>
      left[n] > 0 && !current.has(n) && players[n].slots.includes(courts[i]));
    const tried = new Set();
    for (const l of pairs(free.filter((n) => can(players[n], "esquerda")))) {
      for (const r of pairs(free.filter((n) => can(players[n], "direita") && !l.includes(n)))) {
        const four = [...l, ...r].sort((a, b) => a - b);
        if (tried.has(String(four))) continue;
        tried.add(String(four));
        const next = left.map((v, n) => (four.includes(n) ? v - 1 : v));
        best = Math.max(best, 1 + search(i + 1, next, new Set([...current, ...four])));
      }
    }
    seen.set(key, best);
    return best;
  };
  return search(0, players.map((p) => p.maxGames), new Set());
}

const weeks = JSON.parse(readFileSync(WEEKS_FILE, "utf8"));
test("solver só monta jogos válidos, no total registrado", () => {
  for (const w of weeks) {
    const { valid, errors } = checkGames(solve(w.truth, w.slots), w.truth, w.slots);
    assert.deepEqual(errors, []);
    assert.equal(valid.length, w.bestGames, w.id);
  }
});
test("solver empata com a força bruta nas semanas fáceis e médias", () => {
  for (const w of weeks.filter((w) => w.level !== "hard")) {
    assert.equal(bruteForce(w.truth, w.slots), w.bestGames, w.id);
  }
});
