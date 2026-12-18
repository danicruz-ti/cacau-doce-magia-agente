"""O loop do agente (base da Aula 8): teto, despacho por nome, confirmação humana e trace.

Mudanças para o projeto Cacau Doce Magia®:
- recebe `contexto`: as mensagens de turnos anteriores, já podadas por agente/conversa.py;
- devolve `mensagens` (só as deste turno) e `uso` (tokens somados do turno).
"""

import contextlib
import io
import json
import time

from agente.config import MODELO, criar_cliente
from agente.trace import Trace

RECUSA = ("A ação NÃO foi executada: uma pessoa recusou. Não é falha técnica. "
          "Não tente de novo; explique ao cliente e ofereça outro caminho.")


def _texto(resposta):
    return "\n".join(b.text for b in resposta.content if b.type == "text")


TETO_ITERACOES = 6   # justificativa no README (medido nos traces da avaliação)


def executar_agente(pergunta, cardapio, funcoes, instrucoes="", sensiveis=(), aprovar=None,
                    teto_iteracoes=TETO_ITERACOES, silencioso=True, cliente=None, modelo=MODELO,
                    contexto=None):
    """Roda o agente e devolve {"texto", "concluiu", "trace"}.

    sensiveis: nomes das ferramentas que só rodam com o "sim" de uma pessoa.
    aprovar:   função (nome, argumentos) -> True ou False. Sem ela, nada sensível é executado.
    """
    cliente = cliente or criar_cliente()
    trace = Trace(pergunta, modelo)
    contexto = list(contexto or [])
    historico = contexto + [{"role": "user", "content": pergunta}]

    for volta in range(1, teto_iteracoes + 1):                      # o teto vale sempre
        inicio = time.time()
        extras = {"system": instrucoes} if instrucoes else {}
        resposta = cliente.messages.create(model=modelo, max_tokens=4000, tools=cardapio,
                                           messages=historico, **extras)
        pedidos = [b for b in resposta.content if b.type == "tool_use"]
        trace.registrar(tipo="modelo", volta=volta, segundos=time.time() - inicio, pediu=bool(pedidos),
                        tokens_entrada=resposta.usage.input_tokens, tokens_saida=resposta.usage.output_tokens,
                        texto=_texto(resposta))
        historico.append({"role": "assistant", "content": resposta.content})

        if resposta.stop_reason in ("max_tokens", "refusal"):       # resposta cortada não é conclusão
            trace.estado_final = "cortada" if resposta.stop_reason == "max_tokens" else "recusada"
            break
        if not pedidos:                                             # parada estrutural
            trace.estado_final = "concluiu"
            return {"texto": _texto(resposta), "concluiu": True, "trace": trace,
                    "mensagens": historico[len(contexto):], "uso": trace.uso()}

        resultados = []
        for pedido in pedidos:                                      # um resultado para CADA pedido
            inicio, aprovacao = time.time(), None
            if pedido.name in sensiveis:
                aprovacao = "aprovada" if aprovar and aprovar(pedido.name, pedido.input) else "recusada"
            if aprovacao == "recusada":
                retorno = RECUSA
            elif pedido.name not in funcoes:
                retorno = f"Erro: a ferramenta {pedido.name} não existe."
            else:
                try:
                    saida = io.StringIO()
                    with contextlib.redirect_stdout(saida) if silencioso else contextlib.nullcontext():
                        retorno = funcoes[pedido.name](**pedido.input)
                except Exception as erro:                           # erro de ferramenta vira observação
                    retorno = f"Erro ao executar {pedido.name}: {erro}"
            conteudo = retorno if isinstance(retorno, str) else json.dumps(retorno, ensure_ascii=False)
            tamanho = cliente.messages.count_tokens(
                model=modelo, messages=[{"role": "user", "content": conteudo}]).input_tokens
            trace.registrar(tipo="ferramenta", volta=volta, ferramenta=pedido.name, argumentos=pedido.input,
                            resultado=conteudo[:2000], tamanho_resultado=tamanho,
                            segundos=time.time() - inicio, aprovacao=aprovacao)
            resultados.append({"type": "tool_result", "tool_use_id": pedido.id, "content": conteudo})
        historico.append({"role": "user", "content": resultados})
    else:
        trace.estado_final = "teto"

    trace.historico_final = historico                               # na falha, guardo tudo
    return {"texto": "Não consegui concluir o atendimento. Vou passar para uma pessoa da equipe.",
            "concluiu": False, "trace": trace, "mensagens": historico[len(contexto):], "uso": trace.uso()}
