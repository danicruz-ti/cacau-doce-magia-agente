"""Controle de histórico: uma conversa com várias perguntas, sem deixar o contexto crescer sem fim.

Cada pergunta do cliente é um TURNO. Política (os números ficam aqui, num lugar só):
- os últimos TURNOS_COMPLETOS turnos vão inteiros (com as chamadas de ferramenta), porque o
  cliente costuma continuar o assunto ("pode fechar esse pedido?") e o modelo precisa dos códigos;
- turnos mais antigos vão RESUMIDOS: só a pergunta e a resposta final, sem os resultados das
  ferramentas (são eles que mais gastam tokens);
- acima de MAX_TURNOS, os mais antigos saem do contexto.
Um turno sempre começa com mensagem do cliente e termina com texto do assistente, então podar
por turno nunca separa um tool_use do seu tool_result.

Blocos de "thinking" (raciocínio do modelo) de turnos ANTERIORES são removidos. A API amarra cada
bloco de thinking ao contexto exato em que ele foi criado; como o resumo muda esse contexto, reenviar
o bloco dá erro 400 ("block is bound to a different conversation"). Remover thinking de turnos já
encerrados é permitido: ele só é obrigatório dentro do turno em andamento (no loop de ferramentas).
"""

from agente.ferramentas.fichas import CARDAPIO, FUNCOES, SENSIVEIS
from agente.instrucoes import INSTRUCOES
from agente.loop import executar_agente

MAX_TURNOS = 8
TURNOS_COMPLETOS = 2
TIPOS_DE_RACIOCINIO = ("thinking", "redacted_thinking")


def _tipo(bloco):
    return bloco.get("type") if isinstance(bloco, dict) else getattr(bloco, "type", None)


def sem_raciocinio(mensagem):
    """Cópia da mensagem sem blocos de thinking (texto, tool_use e tool_result ficam)."""
    if mensagem["role"] != "assistant" or isinstance(mensagem["content"], str):
        return mensagem
    blocos = [b for b in mensagem["content"] if _tipo(b) not in TIPOS_DE_RACIOCINIO]
    return {"role": "assistant", "content": blocos or "(sem texto)"}


class Conversa:
    def __init__(self, aprovar=None, cliente=None, max_turnos=MAX_TURNOS, turnos_completos=TURNOS_COMPLETOS):
        self.aprovar = aprovar
        self.cliente = cliente
        self.max_turnos = max_turnos
        self.turnos_completos = turnos_completos
        self.turnos = []          # cada turno: {"pergunta", "resposta", "mensagens"}
        self.uso_total = {"chamadas_ao_modelo": 0, "tokens_entrada": 0, "tokens_saida": 0}

    def contexto(self):
        """As mensagens que vão para o modelo antes da nova pergunta."""
        recentes = self.turnos[-self.max_turnos:]
        mensagens = []
        for posicao, turno in enumerate(recentes):
            completo = posicao >= len(recentes) - self.turnos_completos
            if completo and turno["mensagens"]:
                mensagens += [sem_raciocinio(m) for m in turno["mensagens"]]
            else:
                mensagens += [{"role": "user", "content": turno["pergunta"]},
                              {"role": "assistant", "content": turno["resposta"]}]
        return mensagens

    def perguntar(self, pergunta):
        resultado = executar_agente(pergunta, CARDAPIO, FUNCOES, instrucoes=INSTRUCOES,
                                    sensiveis=SENSIVEIS, aprovar=self.aprovar,
                                    cliente=self.cliente, contexto=self.contexto())
        # turno que não concluiu termina sem texto do assistente: guardo só o resumo
        self.turnos.append({"pergunta": pergunta, "resposta": resultado["texto"],
                            "mensagens": resultado["mensagens"] if resultado["concluiu"] else None})
        for chave, valor in resultado["uso"].items():
            self.uso_total[chave] += valor
        return resultado
