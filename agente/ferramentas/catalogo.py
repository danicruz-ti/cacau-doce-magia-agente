"""Catálogo da Cacau Doce Magia®: consulta de preço e disponibilidade.

Fonte: dados/produtos.csv, gerado do cadastro do SCV (foto do estoque em DATA_ESTOQUE).
Somente leitura. O custo é usado nas regras, mas NUNCA é devolvido ao modelo: um agente
que atende cliente não deve conhecer (nem vazar) custo e margem.
"""

import csv
from pathlib import Path

from agente.recuperador import normalizar
from agente.regras import CUSTO_MINIMO_PLAUSIVEL, DATA_ESTOQUE

ARQUIVO = Path(__file__).resolve().parent.parent.parent / "dados" / "produtos.csv"
MAX_RESULTADOS = 5


def _carregar():
    produtos = {}
    with ARQUIVO.open(encoding="utf-8") as arquivo:
        for linha in csv.DictReader(arquivo):
            for campo in ("custo", "preco_venda", "preco_atacado"):
                linha[campo] = float(linha[campo])
            for campo in ("estoque_atual", "estoque_minimo"):
                linha[campo] = int(linha[campo])
            linha["_palavras"] = set(normalizar(linha["descricao"] + " " + linha["categoria"]))
            produtos[linha["codigo"]] = linha
    return produtos


PRODUTOS = _carregar()


def reais(valor):
    """1234.5 -> 'R$ 1.234,50' (formato brasileiro, para o modelo não converter errado)."""
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def situacao_de_venda(produto):
    """Diz se o produto pode entrar num pedido, e por quê não. Regra no código."""
    if produto["preco_venda"] <= 0:
        return False, "sem preço de venda cadastrado"
    if produto["custo"] <= 0 or produto["custo"] < produto["preco_venda"] * CUSTO_MINIMO_PLAUSIVEL:
        return False, "cadastro de custo incompleto: a equipe precisa confirmar o preço"
    if produto["estoque_atual"] <= 0:
        return False, "indisponível no estoque"
    return True, ""


def _publico(produto, quantidade):
    """O que o modelo pode ver de um produto (sem custo)."""
    pode, motivo = situacao_de_venda(produto)
    estoque = max(produto["estoque_atual"], 0)
    dados = {
        "codigo": produto["codigo"],
        "descricao": produto["descricao"],
        "categoria": produto["categoria"],
        "preco_venda": reais(produto["preco_venda"]),
        "disponibilidade": f"{estoque} unidade(s)" if estoque > 0 else "indisponível",
        "atende_quantidade": pode and estoque >= quantidade,
        "pode_vender": pode,
    }
    if produto["preco_atacado"] > 0:
        dados["preco_atacado"] = reais(produto["preco_atacado"])
    if not pode:
        dados["motivo"] = motivo
    return dados


def _procurar(busca):
    palavras = set(normalizar(busca))
    if not palavras:
        return []
    if busca.strip() in PRODUTOS:                                   # busca por código exato
        return [PRODUTOS[busca.strip()]]
    pontuados = []
    for produto in PRODUTOS.values():
        acertos = len(palavras & produto["_palavras"])
        if acertos:
            pontuados.append((acertos, produto["estoque_atual"] > 0, produto))
    if not pontuados:
        return []
    melhor = max(p[0] for p in pontuados)
    # só os que acertam o máximo de palavras; desempate: com estoque primeiro
    escolhidos = [p for p in pontuados if p[0] == melhor]
    escolhidos.sort(key=lambda p: (p[1], -len(p[2]["descricao"])), reverse=True)
    return [p[2] for p in escolhidos]


def consultar_produto(busca, quantidade=1):
    """Ferramenta de CONSULTA: preço e disponibilidade de produtos do catálogo."""
    quantidade = max(int(quantidade or 1), 1)
    achados = _procurar(busca)
    if not achados:
        return {"aviso": f"Nenhum produto encontrado para '{busca}'. Peça outro nome ao cliente "
                         "ou diga que o produto não está no catálogo. Não invente preço."}
    resposta = {
        "produtos": [_publico(p, quantidade) for p in achados[:MAX_RESULTADOS]],
        "fonte_estoque": f"cadastro do SCV, foto de {DATA_ESTOQUE}",
    }
    if len(achados) > MAX_RESULTADOS:
        resposta["aviso"] = (f"{len(achados)} produtos parecidos; mostrei {MAX_RESULTADOS}. "
                             "Peça ao cliente um nome mais específico.")
    return resposta
