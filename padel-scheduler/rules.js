// As regras do padel e o verificador. Aqui não há IA.
//
// slot:   { id: "ter-19:00", label: "terça, das 19:00 às 20:30", courts: 1 }
// player: { name, side: "esquerda" | "direita" | "ambos", slots: [ids], maxGames }
// game:   { slot, pairA: { left, right }, pairB: { left, right } }

export const LEFT = "esquerda";
export const RIGHT = "direita";
export const BOTH = "ambos";

export const canPlaySide = (player, side) => player.side === side || player.side === BOTH;

/** Os quatro lugares do jogo: quem joga e em qual lado. */
export function lineup(game) {
  return [game.pairA, game.pairB].flatMap((pair) => [
    { name: pair.left, side: LEFT },
    { name: pair.right, side: RIGHT },
  ]);
}

/**
 * Confere todas as regras. Devolve { valid: jogos válidos, errors: textos }.
 * Os jogos são conferidos em ordem: um jogo inválido é descartado e não conta
 * para os limites dos seguintes.
 */
export function checkGames(games, players, slots) {
  const playerByName = new Map(players.map((p) => [p.name, p]));
  const slotById = new Map(slots.map((s) => [s.id, s]));
  const valid = [];
  const errors = [];

  games.forEach((game, index) => {
    const problems = new Set();
    const slot = slotById.get(game.slot);
    const sameSlot = valid.filter((g) => g.slot === game.slot);

    if (!slot) problems.add(`o horário ${game.slot} não existe`);
    else if (sameSlot.length >= slot.courts) problems.add(`${slot.id} só tem ${slot.courts} quadra(s)`);

    const places = lineup(game);
    for (const { name, side } of places) {
      if (places.filter((p) => p.name === name).length > 1) problems.add(`${name} aparece mais de uma vez no jogo`);

      const player = playerByName.get(name);
      if (!player) {
        problems.add(`${name} não está entre quem quer jogar`);
        continue;
      }
      const plays = (g) => lineup(g).some((p) => p.name === name);
      if (!canPlaySide(player, side)) problems.add(`${name} joga na ${player.side}, não na ${side}`);
      if (!player.slots.includes(game.slot)) problems.add(`${name} não pode em ${game.slot}`);
      if (sameSlot.some(plays)) problems.add(`${name} já está em outro jogo em ${game.slot}`);
      if (valid.filter(plays).length >= player.maxGames) problems.add(`${name} passa do limite de ${player.maxGames} jogo(s)`);
    }

    if (problems.size) errors.push(`Jogo ${index + 1} (${game.slot}): ${[...problems].join("; ")}`);
    else valid.push(game);
  });

  return { valid, errors };
}
