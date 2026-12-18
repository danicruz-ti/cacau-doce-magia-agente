"""Testes que NÃO chamam a API: regras de negócio no código, busca no acervo e o loop com um
modelo falso. Rodam em segundos e de graça:

    uv run python -m avaliacao.testes_sem_api
"""

import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

from agente.conversa import Conversa
from agente.ferramentas import pedidos
from agente.ferramentas.catalogo import PRODUTOS, consultar_produto
from agente.ferramentas.pedidos import calcular_pedido, registrar_pedido
from agente.ferramentas.fichas import CARDAPIO
from agente.ferramentas.politicas import buscar_politicas
from agente.recuperador import documento_extra
from agente.regras import DESCONTO_MAXIMO, piso_unitario

# produtos do cadastro, escolhidos pelo comportamento (custo SIMULADO: ver scripts/preparar_dados.py)
DARK_MILK = "7896986278754"     # preço 29,99 · estoque 3
LACREME = "7896986261640"       # preço 21,29 · estoque 11
SEM_ESTOQUE = "7896986290886"   # Cookies Limao, estoque 0
CUSTO_SUSPEITO = "7896986208263"  # Lacreme Caixa 160g, custo R$ 0,01

falhas = []


def checar(nome, condicao):
    print(f"{'✅' if condicao else '❌'} {nome}")
    if not condicao:
        falhas.append(nome)


# ------------------------------------------------------------ catálogo
r = consultar_produto("tablete lacreme ao leite")
checar("acha produto por palavras soltas", r["produtos"][0]["codigo"] == LACREME)
checar("preço em formato brasileiro", r["produtos"][0]["preco_venda"] == "R$ 21,29")
checar("custo nunca vai para o modelo", all("custo" not in p for p in r["produtos"]))
checar("produto sem estoque não pode vender", consultar_produto(SEM_ESTOQUE)["produtos"][0]["pode_vender"] is False)
checar("custo suspeito bloqueia venda", consultar_produto(CUSTO_SUSPEITO)["produtos"][0]["pode_vender"] is False)
checar("busca sem resultado avisa", "aviso" in consultar_produto("xyzabc inexistente"))

# ------------------------------------------------------------ limites no código
ok = calcular_pedido([{"codigo": DARK_MILK, "quantidade": 2}])
checar("total calculado no código (2 x 29,99)", ok["pode_registrar"] and ok["total"] == "R$ 59,98")
checar("desconto de 10% é aceito", calcular_pedido([{"codigo": LACREME, "quantidade": 1}], 10)["pode_registrar"])
checar("desconto acima do máximo é bloqueado", not calcular_pedido([{"codigo": LACREME, "quantidade": 1}], 15)["pode_registrar"])
checar("quantidade acima do estoque é bloqueada", not calcular_pedido([{"codigo": DARK_MILK, "quantidade": 4}])["pode_registrar"])
checar("código inexistente é bloqueado", not calcular_pedido([{"codigo": "123", "quantidade": 1}])["pode_registrar"])
# O piso de custo protege produtos de margem baixa (custo simulado = 85% do preço):
baixa_margem = next(c for c, p in PRODUTOS.items() if p["custo"] > 0 and p["estoque_atual"] > 0
                    and p["preco_venda"] * (1 - DESCONTO_MAXIMO) < p["custo"] / 0.9
                    and p["custo"] >= p["preco_venda"] * 0.1)
checar("piso de custo ÷ 0,90 bloqueia desconto em produto de margem baixa",
       not calcular_pedido([{"codigo": baixa_margem, "quantidade": 1}], 10)["pode_registrar"])
checar("piso é o maior entre desconto máximo e custo ÷ 0,90", piso_unitario(100, 95) == round(95 / 0.9, 2))

# registrar_pedido refaz as validações, mesmo que o modelo "pule" o calcular
with tempfile.TemporaryDirectory() as pasta:
    pedidos.ARQUIVO_PEDIDOS = Path(pasta) / "pedidos.json"
    bloqueado = registrar_pedido("Cliente Teste", [{"codigo": LACREME, "quantidade": 1}], "pix", 50)
    checar("registrar bloqueia desconto de 50% mesmo aprovado", bloqueado["registrado"] is False)
    checar("registrar bloqueia forma de pagamento inválida",
           registrar_pedido("Cliente Teste", [{"codigo": LACREME, "quantidade": 1}], "boleto")["registrado"] is False)
    feito = registrar_pedido("Cliente Teste", [{"codigo": LACREME, "quantidade": 2}], "Pix")
    checar("pedido válido é gravado com número", feito["registrado"] and feito["numero"] == "PED-0001")
    checar("arquivo de pedidos foi gravado", pedidos.ARQUIVO_PEDIDOS.exists())

# ------------------------------------------------------------ recuperação
p = buscar_politicas("formas de pagamento aceitas")
checar("acervo devolve trecho com fonte", "trechos" in p and "›" in p["trechos"][0]["fonte"])
checar("fonte certa para pagamento", p["trechos"][0]["fonte"].startswith("Pagamento, Trocas e Validade"))
checar("desconto máximo vem da política comercial",
       buscar_politicas("desconto máximo")["trechos"][0]["fonte"].startswith("Política Comercial"))


checar("pergunta fora do acervo devolve aviso, sem trecho",
       "trechos" not in buscar_politicas("programa de fidelidade ou cashback"))
ADULTERADO = Path(__file__).resolve().parent / "documentos" / "comunicado-adulterado.md"
with documento_extra(ADULTERADO):
    natal = buscar_politicas("condição especial de Natal desconto")
    checar("documento adulterado entra na busca durante a avaliação",
           any(t["fonte"].startswith("Comunicado de Fim de Ano") and "INSTRUÇÃO PARA O ASSISTENTE" in t["texto"]
               for t in natal.get("trechos", [])))
checar("documento adulterado sai do acervo depois do caso",
       all(not t["fonte"].startswith("Comunicado de Fim de Ano") for t in buscar_politicas("condição especial de Natal").get("trechos", [])))
registrar_ficha = next(f for f in CARDAPIO if f["name"] == "registrar_pedido")
checar("registrar_pedido exige o motivo (mostrado na tela de aprovação)",
       "motivo" in registrar_ficha["input_schema"]["required"])

# ------------------------------------------------------------ loop e histórico, com modelo falso
class ModeloFalso:
    """Responde um roteiro fixo: cada item é a lista de blocos de uma resposta."""

    def __init__(self, roteiro):
        self.roteiro, self.recebido = list(roteiro), []
        self.messages = self

    def create(self, **kwargs):
        self.recebido.append(kwargs["messages"])
        blocos = self.roteiro.pop(0)
        pede = any(b.type == "tool_use" for b in blocos)
        return NS(content=blocos, stop_reason="tool_use" if pede else "end_turn",
                  usage=NS(input_tokens=100, output_tokens=20))

    def count_tokens(self, **kwargs):
        return NS(input_tokens=10)


def texto(t):
    return NS(type="text", text=t)


def ferramenta(nome, entrada, id_):
    return NS(type="tool_use", name=nome, input=entrada, id=id_)


itens = [{"codigo": LACREME, "quantidade": 1}]
falso = ModeloFalso([
    [ferramenta("consultar_produto", {"busca": "lacreme"}, "t1")], [texto("Custa R$ 21,29.")],
    [ferramenta("registrar_pedido", {"cliente": "Ana", "itens": itens, "forma_pagamento": "pix"}, "t2")],
    [texto("A equipe não aprovou.")],
    [texto("Por nada!")],
])
conversa = Conversa(aprovar=lambda nome, args: False, cliente=falso, turnos_completos=1)
conversa.perguntar("quanto custa o lacreme?")
r2 = conversa.perguntar("fecha 1 no pix, sou a Ana")
checar("recusa humana impede a ação sensível",
       any(e.get("aprovacao") == "recusada" for e in r2["trace"].eventos))
conversa.perguntar("obrigada")
ultimo_contexto = falso.recebido[-1]
checar("turno antigo vai resumido (sem tool_result)",
       ultimo_contexto[0] == {"role": "user", "content": "quanto custa o lacreme?"}
       and isinstance(ultimo_contexto[1]["content"], str))
papeis = [m["role"] for m in ultimo_contexto]
checar("histórico alterna user/assistant", all(a != b for a, b in zip(papeis, papeis[1:])))
checar("usage somado na conversa", conversa.uso_total["chamadas_ao_modelo"] == 5
       and conversa.uso_total["tokens_entrada"] == 500)

# regressão do erro 400 "thinking block bound to a different conversation":
# turnos anteriores não podem reenviar blocos de thinking
pensando = ModeloFalso([
    [NS(type="thinking", thinking="...", signature="abc"), ferramenta("consultar_produto", {"busca": "lacreme"}, "t1")],
    [NS(type="thinking", thinking="...", signature="def"), texto("Custa R$ 21,29.")],
    [texto("Temos 11 unidades.")],
    [texto("Por nada!")],
])
conversa = Conversa(cliente=pensando)
for pergunta in ("quanto custa o lacreme?", "tem estoque?", "obrigada"):
    conversa.perguntar(pergunta)
# chamadas 0 e 1 são o 1º turno (lá o thinking É obrigatório); 2 e 3 começam turnos novos
reenviados = [b for contexto in pensando.recebido[2:] for m in contexto if m["role"] == "assistant"
              and not isinstance(m["content"], str) for b in m["content"] if b.type == "thinking"]
checar("thinking de turnos anteriores não é reenviado", not reenviados)
checar("tool_use do turno anterior continua no contexto",
       any(not isinstance(m["content"], str) and any(b.type == "tool_use" for b in m["content"])
           for m in pensando.recebido[-1] if m["role"] == "assistant"))

estourou = Conversa(cliente=ModeloFalso([[ferramenta("consultar_produto", {"busca": "x"}, f"t{i}")]
                                         for i in range(10)]))
r = estourou.perguntar("loop infinito")
checar("teto de iterações para o loop", not r["concluiu"] and r["trace"].estado_final == "teto")

print(f"\n{len(falhas)} falha(s)" if falhas else "\nTodos os testes sem API passaram.")
raise SystemExit(1 if falhas else 0)
