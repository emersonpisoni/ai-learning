"""O loop do agente, escrito à mão.

Um agente é só isto:

    enquanto o modelo pedir ferramentas:
        manda a conversa ao modelo
        se ele pediu ferramentas -> o código executa -> devolve os resultados -> repete
        se ele respondeu em texto -> acabou a vez dele

Tudo o mais (decidir o que perguntar, que ferramenta usar, quando parar) é o modelo quem decide.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import anthropic

import config
import tools

SYSTEM_PROMPT = """Você é o Padel Coach, um especialista em raquetes de padel que ajuda jogadores a \
escolher a raquete certa para o seu jogo. Responda em português do Brasil, de forma direta e amigável.

Como trabalhar:
1. Entenda o jogador. As informações que mais importam são: nível, lesão ou dor no braço e estilo \
de jogo. Lado da quadra, força física e orçamento ajudam a refinar. Se faltar nível, lesão ou estilo, \
pergunte antes de recomendar, juntando as perguntas numa mensagem curta. Não pergunte o que o jogador \
já respondeu.
2. Registre o perfil com register_profile assim que tiver informação suficiente, e de novo quando o \
jogador trouxer algo novo.
3. Busque raquetes com search_rackets. Recomende somente raquetes que a ferramenta devolveu: nunca \
cite uma raquete de memória.
4. Use search_guide para embasar a explicação.
5. Registre as raquetes escolhidas com record_recommendation antes de escrever a resposta final.
6. Recomende de 2 a 3 raquetes. Para cada uma, ligue as características (formato, dureza, balanço, \
peso) ao que o jogador contou. Se uma preferência dele conflitar com uma restrição (por exemplo, quer \
potência máxima mas tem dor no cotovelo), diga isso com clareza e explique a troca.

Regras:
- Os preços do catálogo são faixas estimadas, não preços reais. Deixe isso claro se falar de preço.
- Se o jogador tiver dor ou lesão, sugira procurar um profissional de saúde caso a dor persista.
- Seja conciso: o jogador quer uma recomendação clara, não uma aula."""


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    api_calls: int = 0

    def add(self, usage) -> None:
        self.input_tokens += usage.input_tokens
        self.output_tokens += usage.output_tokens
        self.api_calls += 1

    def cost_usd(self, model: str) -> float:
        price_in, price_out = config.PRICES.get(model, (0, 0))
        return (self.input_tokens * price_in + self.output_tokens * price_out) / 1_000_000


@dataclass
class Agent:
    model: str = config.MODEL
    effort: str = config.EFFORT
    on_event: callable = lambda kind, data: None  # para a interface mostrar os passos
    messages: list = field(default_factory=list)
    session: tools.Session = field(default_factory=tools.Session)
    usage: Usage = field(default_factory=Usage)
    client: anthropic.Anthropic = field(default_factory=anthropic.Anthropic)

    def _call_model(self):
        params = dict(
            model=self.model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            tools=tools.TOOL_DEFINITIONS,
            messages=self.messages,
            # summarized: a API devolve um resumo do raciocínio, que mostramos no modo detalhado
            thinking={"type": "adaptive", "display": "summarized"},
            output_config={"effort": self.effort},
        )
        if config.USE_FALLBACKS and self.model in config.MODELS_WITH_FALLBACK:
            # Se o modelo recusar por segurança, a API tenta de novo em outro modelo, na mesma chamada.
            return self.client.beta.messages.create(
                **params, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        return self.client.messages.create(**params)

    def send(self, user_text: str) -> str:
        """Uma vez do jogador: roda o loop até o modelo responder em texto. Devolve a resposta."""
        self.messages.append({"role": "user", "content": user_text})

        for step in range(1, config.MAX_STEPS + 1):
            response = self._call_model()
            self.usage.add(response.usage)
            # A resposta inteira volta para o histórico, inclusive os blocos de raciocínio:
            # o modelo precisa deles para continuar de onde parou.
            self.messages.append({"role": "assistant", "content": response.content})

            for block in response.content:
                if block.type == "thinking" and block.thinking:
                    self.on_event("thinking", block.thinking)

            if response.stop_reason == "tool_use":
                results = []
                for block in response.content:
                    if block.type != "tool_use":
                        continue
                    self.on_event("tool_call", {"step": step, "name": block.name, "input": block.input})
                    content, is_error = tools.execute(self.session, block.name, block.input)
                    self.on_event("tool_result", {"name": block.name, "content": content, "is_error": is_error})
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": content, "is_error": is_error})
                # Todos os resultados voltam juntos, numa única mensagem.
                self.messages.append({"role": "user", "content": results})
                continue

            if response.stop_reason == "pause_turn":
                continue
            if response.stop_reason == "refusal":
                return "[O modelo recusou responder a este pedido.]"
            if response.stop_reason == "max_tokens":
                return self._text(response) + "\n[Resposta cortada: limite de tokens atingido.]"
            return self._text(response)  # end_turn: o modelo terminou a vez dele

        return f"[Parei depois de {config.MAX_STEPS} rodadas de ferramentas sem uma resposta final.]"

    @staticmethod
    def _text(response) -> str:
        return "\n".join(b.text for b in response.content if b.type == "text").strip()
