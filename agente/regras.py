"""Regras comerciais que o CÓDIGO garante, independentemente do que o modelo decidir.

Tudo o que é limite de negócio fica aqui, num lugar só, para ser fácil de revisar e de testar.
O modelo não vê estes números diretamente: ele só recebe "pode" ou "não pode" das ferramentas.

Valores confirmados pela Cacau Doce Magia® em 17/12/2026.
"""

# Desconto máximo sobre o preço de venda cadastrado no SCV.
DESCONTO_MAXIMO = 0.10

# Custo variável (taxas, embalagem, etc.), igual ao parâmetro do Painel Financeiro.
CUSTO_VARIAVEL = 0.10

# Piso absoluto: o preço final nunca pode ficar abaixo de custo ÷ (1 − CV).
# Com CV de 10%, é custo ÷ 0,90: abaixo disso a venda dá prejuízo.
FATOR_PISO_CUSTO = 1 - CUSTO_VARIAVEL

# Um custo menor que 10% do preço de venda é tratado como cadastro suspeito
# (ex.: custo R$ 0,01). O agente não fecha pedido desse produto.
CUSTO_MINIMO_PLAUSIVEL = 0.10

# Limites de um pedido registrado pelo agente. Acima disso, vai para a equipe (confirmado em 17/12).
# Atacado começa em 100 unidades POR PRODUTO: fica acima de MAX_UNIDADES_POR_ITEM de propósito,
# então pedido de atacado nunca é fechado pelo agente, sempre pela equipe.
MAX_ITENS_DIFERENTES = 15
MAX_UNIDADES_POR_ITEM = 50
MAX_VALOR_PEDIDO = 2000.00

# Formas de pagamento aceitas (as que aparecem nas vendas reais do PDV).
FORMAS_PAGAMENTO = ("pix", "debito", "credito", "dinheiro")

# Data da foto do estoque (arquivo do SCV usado para gerar dados/produtos.csv).
DATA_ESTOQUE = "03/12/2026"


def piso_unitario(preco_venda, custo):
    """Menor preço unitário aceito: o maior entre (preço − desconto máximo) e custo ÷ 0,90."""
    return round(max(preco_venda * (1 - DESCONTO_MAXIMO), custo / FATOR_PISO_CUSTO), 2)
