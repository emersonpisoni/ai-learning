// Solver: acha o MAIOR número de jogos possível, com garantia.
// Não dizemos COMO montar os jogos, só o que é permitido e o que maximizar.
import loadHighs from "highs";
import { LEFT, RIGHT, canPlaySide } from "./rules.js";

const highs = await loadHighs();

export function solve(players, slots) {
  // Decisões possíveis: o jogador p joga no horário s, no lado side? (0 ou 1)
  const choices = players.flatMap((player, p) =>
    slots.flatMap((slot, s) =>
      [LEFT, RIGHT]
        .filter((side) => player.slots.includes(slot.id) && canPlaySide(player, side))
        .map((side) => ({ p, s, side, id: `x_${p}_${s}_${side === LEFT ? "L" : "R"}` })),
    ),
  );
  if (!choices.length) return [];
  const sum = (list) => list.map((c) => c.id).join(" + ");
  const rules = [];

  slots.forEach((_, s) => {
    const here = choices.filter((c) => c.s === s);
    // Cada jogo (g_s = jogos no horário s) tem exatamente 2 esquerdas e 2 direitas.
    for (const side of [LEFT, RIGHT]) {
      const onSide = here.filter((c) => c.side === side);
      rules.push(`${onSide.length ? sum(onSide) + " " : ""}- 2 g_${s} = 0`);
    }
    // Ninguém ocupa dois lugares no mesmo horário.
    players.forEach((_, p) => {
      const mine = here.filter((c) => c.p === p);
      if (mine.length > 1) rules.push(`${sum(mine)} <= 1`);
    });
  });
  // Limite semanal de cada um.
  players.forEach((player, p) => {
    const mine = choices.filter((c) => c.p === p);
    if (mine.length) rules.push(`${sum(mine)} <= ${player.maxGames}`);
  });

  const model = [
    "Maximize",
    ` total: ${slots.map((_, s) => `g_${s}`).join(" + ")}`,
    "Subject To",
    ...rules.map((rule, i) => ` r${i}: ${rule}`),
    "Bounds",
    ...slots.map((slot, s) => ` 0 <= g_${s} <= ${slot.courts}`),
    "General",
    ` ${slots.map((_, s) => `g_${s}`).join(" ")}`,
    "Binary",
    ` ${choices.map((c) => c.id).join(" ")}`,
    "End",
  ].join("\n");

  const solution = highs.solve(model);
  if (solution.Status !== "Optimal") throw new Error(`solver parou em ${solution.Status}`);
  const value = (id) => Math.round(solution.Columns[id].Primal);

  // Transforma as decisões em jogos com duas duplas.
  return slots.flatMap((slot, s) => {
    const chosen = (side) =>
      choices.filter((c) => c.s === s && c.side === side && value(c.id)).map((c) => players[c.p].name);
    const lefts = chosen(LEFT);
    const rights = chosen(RIGHT);
    return Array.from({ length: value(`g_${s}`) }, (_, i) => ({
      slot: slot.id,
      pairA: { left: lefts[2 * i], right: rights[2 * i] },
      pairB: { left: lefts[2 * i + 1], right: rights[2 * i + 1] },
    }));
  });
}
