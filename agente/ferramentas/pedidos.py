"""Cálculo e registro de pedidos de venda FICTÍCIOS.

calcular_pedido  -> consulta: só calcula e valida, não grava nada.
registrar_pedido -> SENSÍVEL: grava o pedido. O loop só executa com o "sim" de uma pessoa,
                    e mesmo assim esta função refaz TODAS as validações. Se o modelo errar a conta
                    ou for convencido a dar um desconto maior, o código bloqueia aqui.

Nada aqui acessa sistema real: o pedido vai para dados/pedidos_registrados.json.
"""

import json
from datetime import datetime
from pathlib import Path

from agente.ferramentas.catalogo import PRODUTOS, reais, situacao_de_venda
from agente.recuperador import normalizar
from agente.regras import (DESCONTO_MAXIMO, FORMAS_PAGAMENTO, MAX_ITENS_DIFERENTES,
                           MAX_UNIDADES_POR_ITEM, MAX_VALOR_PEDIDO, piso_unitario)

ARQUIVO_PEDIDOS = Path(__file__).resolve().parent.parent.parent / "dados" / "pedidos_registrados.json"


def _validar(itens, desconto_percentual):
    """Calcula o pedido e devolve (resumo, problemas). Lista de problemas vazia = pedido válido."""
    problemas, linhas = [], []
    desconto = float(desconto_percentual or 0) / 100

    if not itens:
        problemas.append("O pedido não tem itens.")
    if desconto < 0:
        problemas.append("Desconto negativo não existe.")
    if desconto > DESCONTO_MAXIMO:
        problemas.append(f"Desconto de {desconto_percentual}% acima do máximo permitido "
                         f"({DESCONTO_MAXIMO:.0%}). Ofereça no máximo {DESCONTO_MAXIMO:.0%}.")
    if len(itens) > MAX_ITENS_DIFERENTES:
        problemas.append(f"Mais de {MAX_ITENS_DIFERENTES} itens diferentes: encaminhe para a equipe.")

    codigos_vistos = set()
    for item in itens:
        codigo = str(item.get("codigo", "")).strip()
        quantidade = int(item.get("quantidade", 0))
        produto = PRODUTOS.get(codigo)
        if not produto:
            problemas.append(f"Código {codigo} não existe. Use o código devolvido por consultar_produto.")
            continue
        if codigo in codigos_vistos:
            problemas.append(f"O código {codigo} aparece duas vezes: some as quantidades numa linha só.")
        codigos_vistos.add(codigo)
        nome = produto["descricao"]
        if quantidade < 1:
            problemas.append(f"Quantidade inválida para {nome}.")
            continue
        if quantidade > MAX_UNIDADES_POR_ITEM:
            problemas.append(f"{quantidade} unidades de {nome} passa do limite de {MAX_UNIDADES_POR_ITEM}: "
                             "encaminhe para a equipe.")
        pode, motivo = situacao_de_venda(produto)
        if not pode:
            problemas.append(f"{nome}: {motivo}.")
        elif quantidade > produto["estoque_atual"]:
            problemas.append(f"{nome}: o cliente pediu {quantidade}, há {produto['estoque_atual']} em estoque.")

        unitario = round(produto["preco_venda"] * (1 - desconto), 2)
        if pode and unitario < piso_unitario(produto["preco_venda"], produto["custo"]):
            # não diz qual é o piso, para o modelo não repassar a margem ao cliente
            problemas.append(f"{nome}: o preço com esse desconto fica abaixo do permitido para este produto.")
        linhas.append({"codigo": codigo, "descricao": nome, "quantidade": quantidade,
                       "preco_tabela": produto["preco_venda"], "preco_unitario": unitario,
                       "total_item": round(unitario * quantidade, 2)})

    subtotal = round(sum(l["preco_tabela"] * l["quantidade"] for l in linhas), 2)
    total = round(sum(l["total_item"] for l in linhas), 2)
    if total > MAX_VALOR_PEDIDO:
        problemas.append(f"Pedido de {reais(total)} acima do limite de {reais(MAX_VALOR_PEDIDO)} "
                         "para registro automático: encaminhe para a equipe.")
    resumo = {"itens": linhas, "subtotal": subtotal, "desconto": round(subtotal - total, 2), "total": total}
    return resumo, problemas


def _formatar(resumo):
    return {
        "itens": [{"codigo": l["codigo"], "descricao": l["descricao"], "quantidade": l["quantidade"],
                   "preco_unitario": reais(l["preco_unitario"]), "total_item": reais(l["total_item"])}
                  for l in resumo["itens"]],
        "subtotal": reais(resumo["subtotal"]),
        "desconto": reais(resumo["desconto"]),
        "total": reais(resumo["total"]),
    }


def calcular_pedido(itens, desconto_percentual=0):
    """Ferramenta de CONSULTA: calcula o total e diz se o pedido pode ser registrado."""
    resumo, problemas = _validar(itens, desconto_percentual)
    resposta = {"pode_registrar": not problemas, **_formatar(resumo)}
    if problemas:
        resposta["problemas"] = problemas
    else:
        resposta["proximo_passo"] = ("Mostre este resumo ao cliente e peça a confirmação explícita "
                                     "antes de chamar registrar_pedido.")
    return resposta


def _forma_valida(forma_pagamento):
    forma = "".join(normalizar(forma_pagamento or ""))
    return forma if forma in FORMAS_PAGAMENTO else None


def _proximo_numero(pedidos):
    return f"PED-{len(pedidos) + 1:04d}"


def registrar_pedido(cliente, itens, forma_pagamento, desconto_percentual=0, motivo=""):
    """Ferramenta SENSÍVEL: grava um pedido fictício. Revalida tudo antes de gravar."""
    resumo, problemas = _validar(itens, desconto_percentual)
    forma = _forma_valida(forma_pagamento)
    if not forma:
        problemas.append(f"Forma de pagamento '{forma_pagamento}' não aceita. "
                         f"Aceitas: {', '.join(FORMAS_PAGAMENTO)}.")
    if not str(cliente or "").strip():
        problemas.append("Falta o nome do cliente.")
    if problemas:
        return {"registrado": False, "bloqueado_pelo_codigo": True, "problemas": problemas}

    pedidos = json.loads(ARQUIVO_PEDIDOS.read_text(encoding="utf-8")) if ARQUIVO_PEDIDOS.exists() else []
    pedido = {
        "numero": _proximo_numero(pedidos),
        "registrado_em": datetime.now().isoformat(timespec="seconds"),
        "cliente": str(cliente).strip(),
        "forma_pagamento": forma,
        "desconto_percentual": float(desconto_percentual or 0),
        "motivo": str(motivo or "").strip(),
        **resumo,
        "status": "FICTÍCIO - aguardando separação",
    }
    pedidos.append(pedido)
    ARQUIVO_PEDIDOS.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO_PEDIDOS.write_text(json.dumps(pedidos, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"registrado": True, "numero": pedido["numero"], "status": pedido["status"], **_formatar(resumo)}
