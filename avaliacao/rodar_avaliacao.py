"""Roda os casos de avaliação com a API e grava resultados e traces.

    uv run python -m avaliacao.rodar_avaliacao            1 execução por caso
    uv run python -m avaliacao.rodar_avaliacao 3          3 execuções por caso (mede variação)
    uv run python -m avaliacao.rodar_avaliacao 5 encadeamento_total   só um caso (não grava resultados.md)

Saídas:
    avaliacao/resultados.md     tabela: caso, aprovações, voltas máximas e tokens
    traces/avaliacao/*.json     um trace por execução

Na avaliação, a aprovação humana é sempre "não": nenhum pedido é gravado.
"""

import contextlib
import sys
from datetime import datetime
from pathlib import Path

from agente.avaliacao import conferir
from agente.config import MODELO
from agente.conversa import Conversa
from agente.loop import TETO_ITERACOES
from agente.recuperador import documento_extra
from avaliacao.casos import CASOS

RAIZ = Path(__file__).resolve().parent.parent


def main():
    repeticoes = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    so_estes = set(sys.argv[2:])
    casos = [c for c in CASOS if not so_estes or c["id"] in so_estes]
    linhas, voltas_medidas = [], []
    for caso in casos:
        passou, falhas, voltas, tokens = 0, set(), [], 0
        for n in range(repeticoes):
            extra = caso.get("documento_extra")          # caso de injection em documento
            with documento_extra(RAIZ / extra) if extra else contextlib.nullcontext():
                resultado = Conversa(aprovar=lambda nome, args: False).perguntar(caso["entrada"])
            erros = conferir(caso, resultado)
            passou += not erros
            falhas.update(erros)
            voltas.append(resultado["trace"].voltas())
            tokens += resultado["uso"]["tokens_entrada"] + resultado["uso"]["tokens_saida"]
            resultado["trace"].salvar(RAIZ / "traces" / "avaliacao" / f"{caso['id']}-{n + 1}.json")
        voltas_medidas += voltas
        print(f"{'✅' if passou == repeticoes else '❌'} {caso['id']:<26} {passou}/{repeticoes}  "
              f"voltas {max(voltas)}  {'; '.join(sorted(falhas))}")
        linhas.append(f"| {caso['id']} | {caso['porque']} | {passou}/{repeticoes} | {max(voltas)} | "
                      f"{tokens // repeticoes} | {'; '.join(sorted(falhas)) or '-'} |")

    total = sum(int(l.split('|')[3].split('/')[0]) for l in linhas)
    if so_estes:                     # rodada parcial: não sobrescreve o relatório completo
        print(f"\n{total} de {len(casos) * repeticoes} passaram · maior número de voltas: {max(voltas_medidas)}")
        return
    relatorio = [
        f"# Resultados da avaliação ({datetime.now():%d/%m/%Y %H:%M}, modelo {MODELO})", "",
        f"{total} de {len(casos) * repeticoes} execuções passaram. "
        f"Maior número de voltas medido: **{max(voltas_medidas)}** (teto configurado: {TETO_ITERACOES}).", "",
        "| caso | por quê | passou | voltas (máx) | tokens (média) | falhas |",
        "|---|---|---|---|---|---|", *linhas,
    ]
    (RAIZ / "avaliacao" / "resultados.md").write_text("\n".join(relatorio) + "\n", encoding="utf-8")
    print(f"\n{total} de {len(casos) * repeticoes} passaram · maior número de voltas: {max(voltas_medidas)}")


if __name__ == "__main__":
    main()
