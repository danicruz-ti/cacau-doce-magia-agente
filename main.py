"""Atendimento no terminal: o Agente Comercial da Cacau Doce Magia®.

    uv run python main.py            conversa normal
    uv run python main.py --trace    mostra o trace de cada resposta

Quem digita faz o papel do CLIENTE. Quando o agente pedir para registrar um pedido, quem digita
também faz o papel da PESSOA DA EQUIPE que aprova (s) ou recusa (n).
Cada resposta grava um trace em traces/.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from agente.config import MODELO
from agente.conversa import Conversa
from agente.ferramentas.pedidos import calcular_pedido
from agente.regras import DATA_ESTOQUE

PASTA_TRACES = Path(__file__).resolve().parent / "traces"


def aprovar_no_terminal(nome, argumentos):
    """Confirmação humana: mostra o que vai ser gravado e espera s/n."""
    resumo = calcular_pedido(argumentos.get("itens", []), argumentos.get("desconto_percentual", 0))
    print("\n" + "=" * 60)
    print(f"APROVAÇÃO NECESSÁRIA · ferramenta: {nome}")
    print(f"cliente: {argumentos.get('cliente')} · pagamento: {argumentos.get('forma_pagamento')}")
    print(f"por que o agente quer registrar: {argumentos.get('motivo') or '(o agente não informou)'}")
    print("efeito: grava o pedido (fictício) em dados/pedidos_registrados.json")
    for item in resumo["itens"]:
        print(f"  {item['quantidade']} x {item['descricao']} ({item['preco_unitario']}) = {item['total_item']}")
    print(f"  subtotal {resumo['subtotal']} · desconto {resumo['desconto']} · TOTAL {resumo['total']}")
    if resumo.get("problemas"):
        print("  ATENÇÃO, o código vai bloquear:", *resumo["problemas"], sep="\n   - ")
    print("=" * 60)
    return input("Aprovar o registro? (s/n) ").strip().lower() == "s"


def main():
    mostrar_trace = "--trace" in sys.argv
    conversa = Conversa(aprovar=aprovar_no_terminal)
    print(f"Cacau Doce Magia® · Agente Comercial · modelo {MODELO} · estoque de {DATA_ESTOQUE}")
    print("Digite a mensagem do cliente. 'sair' encerra.\n")
    while True:
        try:
            pergunta = input("cliente> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if pergunta.lower() in ("sair", "exit", "quit"):
            break
        if not pergunta:
            continue
        resultado = conversa.perguntar(pergunta)
        print(f"\nagente> {resultado['texto']}\n")
        trace, uso = resultado["trace"], resultado["uso"]
        if mostrar_trace:
            trace.mostrar()
        print(f"   [uso] {uso['chamadas_ao_modelo']} chamadas · {uso['tokens_entrada']} entrada · "
              f"{uso['tokens_saida']} saída · ferramentas: {trace.ferramentas() or 'nenhuma'}\n")
        trace.salvar(PASTA_TRACES / f"{datetime.now():%Y%m%d-%H%M%S}-{trace.trace_id}.json")
    total = conversa.uso_total
    print(f"\nFim. Uso da conversa: {json.dumps(total, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
