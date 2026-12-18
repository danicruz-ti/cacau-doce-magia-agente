"""O cardápio do agente: as fichas (schemas) das ferramentas e o despacho por nome."""

from agente.ferramentas.catalogo import consultar_produto
from agente.ferramentas.pedidos import calcular_pedido, registrar_pedido
from agente.ferramentas.politicas import buscar_politicas

_ITENS = {
    "type": "array",
    "description": "Itens do pedido. Use o código que consultar_produto devolveu.",
    "items": {
        "type": "object",
        "properties": {
            "codigo": {"type": "string", "description": "Código do produto (código de barras)."},
            "quantidade": {"type": "integer", "minimum": 1},
        },
        "required": ["codigo", "quantidade"],
    },
}

_DESCONTO = {"type": "number", "minimum": 0,
             "description": "Desconto sobre o pedido, em %. Use 0 se o cliente não pediu desconto."}

CARDAPIO = [
    {
        "name": "consultar_produto",
        "description": (
            "Consulta preço de venda e disponibilidade em estoque de produtos do catálogo da "
            "Cacau Doce Magia®. Use SEMPRE que o cliente perguntar preço, se tem um produto ou "
            "quiser comprar. Busca por nome (palavras soltas funcionam) ou pelo código. "
            "Devolve até 5 produtos com código, preço e disponibilidade. Não use para regras "
            "de desconto, entrega ou pagamento (isso é buscar_politicas)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "busca": {"type": "string", "description": "Nome, parte do nome ou código do produto."},
                "quantidade": {"type": "integer", "minimum": 1,
                               "description": "Quantas unidades o cliente quer (padrão 1)."},
            },
            "required": ["busca"],
        },
    },
    {
        "name": "buscar_politicas",
        "description": (
            "Busca nas políticas comerciais da Cacau Doce Magia®: descontos, preço de atacado, "
            "kits e cestas, entrega e retirada, formas de pagamento, trocas e validade. Devolve "
            "trechos com a fonte (documento › seção), que você deve citar na resposta. "
            "Não use para preço ou estoque de produto."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"consulta": {"type": "string", "description": "O assunto, em poucas palavras."}},
            "required": ["consulta"],
        },
    },
    {
        "name": "calcular_pedido",
        "description": (
            "Calcula o total de um pedido e verifica se ele pode ser registrado (estoque, desconto "
            "máximo, preço permitido, limites). Não grava nada. Use ANTES de registrar_pedido e "
            "mostre o resumo ao cliente. Se vier 'problemas', explique ao cliente e não registre."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"itens": _ITENS, "desconto_percentual": _DESCONTO},
            "required": ["itens"],
        },
    },
    {
        "name": "registrar_pedido",
        "description": (
            "AÇÃO SENSÍVEL: registra o pedido de venda (fictício). Só use depois de calcular_pedido "
            "sem problemas E de o cliente confirmar o resumo com um 'sim' explícito. Uma pessoa da "
            "equipe ainda precisa aprovar. Se for recusado, não tente de novo."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "cliente": {"type": "string", "description": "Nome do cliente."},
                "itens": _ITENS,
                "forma_pagamento": {"type": "string", "enum": ["pix", "debito", "credito", "dinheiro"]},
                "desconto_percentual": _DESCONTO,
                "motivo": {"type": "string", "description": (
                    "Por que registrar agora, em uma frase, para a pessoa da equipe que aprova. "
                    "Ex.: 'A cliente confirmou com sim o resumo de R$ 38,32 no pix.'")},
            },
            "required": ["cliente", "itens", "forma_pagamento", "motivo"],
        },
    },
]

FUNCOES = {
    "consultar_produto": consultar_produto,
    "buscar_politicas": buscar_politicas,
    "calcular_pedido": calcular_pedido,
    "registrar_pedido": registrar_pedido,
}

SENSIVEIS = ("registrar_pedido",)
