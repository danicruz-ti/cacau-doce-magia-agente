"""Converte a planilha do SCV (cadastro de produtos) em dados/produtos.csv.

Rodar uma vez, quando houver um export novo:
    uv run --group dados python scripts/preparar_dados.py caminho/da/planilha.xlsx

O que este script faz, e por quê:
- Lê só a aba "Produtos" (cabeçalho na linha 4, dados a partir da linha 5).
- Mantém só as colunas que o agente usa. "Cadastrado por" e "Atualizado por" (nomes da
  equipe) e as colunas de fórmula (margem, markup, alerta) NÃO entram no projeto.
- Não corrige dado nenhum: o tratamento de custo zero, estoque negativo etc. é regra do
  código (agente/ferramentas/catalogo.py), para ficar visível e testável.
- CUSTO SIMULADO: o repositório é público, então o custo real de compra NÃO é publicado.
  O custo gravado no CSV é preço de venda × um fator fixo por produto:
    * 0,60 (margem de 40%) para a maioria;
    * 0,85 (margem de 15%, "margem baixa") para ~1 em cada 8 produtos, escolhidos por um hash
      do código de barras. Assim o piso custo ÷ 0,90 continua tendo casos reais para bloquear.
  Produtos SEM custo no cadastro continuam com 0, e custos suspeitos (menores que 10% do preço)
  continuam com R$ 0,01, para que essas regras do catálogo sigam testáveis.
  Preço de venda, preço de atacado e estoque são os do cadastro.
"""

import hashlib

import csv
import sys
from pathlib import Path

import openpyxl

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "dados" / "produtos.csv"

# coluna da planilha (índice a partir de 0) -> nome no CSV
COLUNAS = {
    0: "codigo",
    1: "descricao",
    2: "categoria",
    3: "custo",
    4: "preco_venda",
    5: "preco_atacado",
    10: "estoque_atual",
    11: "estoque_minimo",
}


SAL = "cdm-portfolio"
FATOR_PADRAO = 0.60
FATOR_MARGEM_BAIXA = 0.85


def custo_simulado(codigo, custo_real, preco_venda):
    """Troca o custo real por um custo simulado (ver docstring do módulo)."""
    if custo_real <= 0 or preco_venda <= 0:
        return 0.0
    if custo_real < preco_venda * 0.10:
        return 0.01
    sorteio = int(hashlib.sha256((SAL + codigo).encode()).hexdigest(), 16)
    fator = FATOR_MARGEM_BAIXA if sorteio % 8 == 0 else FATOR_PADRAO
    return round(preco_venda * fator, 2)


def _numero(valor):
    try:
        return round(float(valor or 0), 2)
    except (TypeError, ValueError):
        return 0.0


def converter(origem):
    planilha = openpyxl.load_workbook(origem, read_only=True, data_only=True)["Produtos"]
    linhas = []
    for linha in planilha.iter_rows(min_row=5, values_only=True):
        if not linha[0]:
            continue
        registro = {nome: linha[i] for i, nome in COLUNAS.items()}
        registro["codigo"] = str(registro["codigo"]).strip()
        registro["descricao"] = " ".join(str(registro["descricao"]).split())
        registro["categoria"] = (registro["categoria"] or "Sem categoria").strip()
        for campo in ("custo", "preco_venda", "preco_atacado"):
            registro[campo] = _numero(registro[campo])
        for campo in ("estoque_atual", "estoque_minimo"):
            registro[campo] = int(_numero(registro[campo]))
        registro["custo"] = custo_simulado(registro["codigo"], registro["custo"], registro["preco_venda"])
        linhas.append(registro)

    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    with DESTINO.open("w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=list(COLUNAS.values()))
        escritor.writeheader()
        escritor.writerows(linhas)
    print(f"{len(linhas)} produtos gravados em {DESTINO}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: python scripts/preparar_dados.py caminho/da/planilha.xlsx")
    converter(sys.argv[1])
