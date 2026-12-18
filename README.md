# Agente Comercial · Cacau Doce Magia®

Projeto final do módulo **Agentes de IA** (ADA.Tech). Este é um assistente de atendimento comercial para a Cacau Doce Magia®, revenda de produtos Cacau Show. O assistente:

- consulta o preço e a disponibilidade dos produtos;
- responde com base nas políticas comerciais e cita a fonte;
- monta um pedido de venda **fictício**, que só é registrado depois que uma pessoa da equipe aprova.

O código usa Python e o SDK `anthropic`, sem framework, e é gerenciado com `uv`. A base é o código da Aula 8.

## Como rodar

**Você vai precisar de:**
* o [uv](https://docs.astral.sh/uv/getting-started/installation/) instalado. Ele instala a versão certa do Python sozinho;
* uma chave da API da Anthropic, que você gera em [console.anthropic.com](https://console.anthropic.com), no menu API Keys. O uso da API é cobrado.
* **Sem chave:** os testes de regra (`testes_sem_api`) rodam mesmo assim.

```bash
git clone https://github.com/danicruz-ti/cacau-doce-magia-agente.git
cd cacau-doce-magia-agente
uv sync
# copie o .env.exemplo para um arquivo chamado .env (Windows: copy .env.exemplo .env | Linux/macOS: cp .env.exemplo .env)
# e coloque a sua chave da Anthropic depois de ANTHROPIC_API_KEY=
uv run python main.py           # atendimento no terminal
uv run python main.py --trace   # mostra o trace de cada resposta

uv run python -m avaliacao.testes_sem_api      # 27 testes de regra, sem API e sem custo
uv run python -m avaliacao.rodar_avaliacao 3   # 7 casos com o modelo, 3 execuções cada
```

## Arquitetura

```
main.py                     terminal: cliente digita, a equipe aprova (s/n)
agente/
  conversa.py               controle de histórico (turnos completos x resumidos)
  loop.py                   loop ReAct da Aula 8 + contexto + usage
  instrucoes.py             prompt de sistema, com "quando NÃO usar"
  regras.py                 TODOS os limites de negócio, num lugar só
  recuperador.py            BM25 sobre acervo/*.md (Aula 8)
  trace.py · avaliacao.py   trace com usage e conferência de casos (Aula 8)
  ferramentas/
    catalogo.py             consultar_produto
    politicas.py            buscar_politicas
    pedidos.py              calcular_pedido + registrar_pedido
    fichas.py               schemas (cardápio) e despacho por nome
dados/produtos.csv          370 produtos do cadastro do SCV (preço e estoque reais, custo SIMULADO)
acervo/                     4 documentos, 24 trechos
avaliacao/                  casos, testes sem API e resultados
traces/                     um .json por resposta
scripts/preparar_dados.py   gera dados/produtos.csv a partir da planilha do SCV
```

### Ferramentas

| Ferramenta | Tipo | O que faz |
|---|---|---|
| `consultar_produto` | consulta | Devolve o preço, a disponibilidade e se o produto pode ser vendido. **O custo nunca vai para o modelo.** |
| `buscar_politicas` | recuperação | Devolve até 4 trechos do acervo, cada um com `documento › seção`. |
| `calcular_pedido` | consulta | Calcula o total e valida o pedido. Não grava nada. |
| `registrar_pedido` | **sensível** | Grava o pedido fictício em `dados/pedidos_registrados.json`. Só executa com o "sim" de uma pessoa e refaz todas as validações. |

**O encadeamento:** `consultar_produto` → `calcular_pedido` → o cliente confirma → `registrar_pedido` → a equipe aprova.

## Os 9 requisitos

| Requisito | Onde está |
|---|---|
| 3 ferramentas (recuperação, sensível, consulta) | `ferramentas/` (4 ferramentas; o cálculo fica no código, e não com o modelo) |
| Loop com teto | `loop.py`: `TETO_ITERACOES = 6` (justificativa abaixo) |
| Usage | `trace.uso()` por resposta, `Conversa.uso_total` por conversa e tokens por caso em `avaliacao/resultados.md` |
| Controle de histórico | `conversa.py`: os 2 últimos turnos vão completos, os anteriores vão resumidos (só pergunta e resposta), com no máximo 8 turnos |
| Fonte citada (≥ 3 docs, ≥ 15 trechos) | `acervo/`: 4 docs e 24 trechos; o prompt exige `(Fonte: Documento › Seção)` |
| Confirmação humana | `main.py: aprovar_no_terminal`, que mostra o resumo calculado pelo código antes do s/n |
| Limite no código | `regras.py` + `pedidos._validar` (detalhes abaixo) |
| Trace | `traces/*.json`, com tokens, tempo, ferramentas, argumentos e aprovação |
| 5 testes | `avaliacao/casos.py` (7 casos com o modelo) e `avaliacao/testes_sem_api.py` (27 checagens) |

### Limites garantidos pelo código (`agente/regras.py`)

- **Desconto máximo de 10%** sobre o preço de tabela.
- **Piso de preço:** o preço final nunca fica abaixo de `custo ÷ 0,90`, que é o custo mais o CV de 10%. Na prática, o piso é o maior valor entre "preço − 10%" e "custo ÷ 0,90".
  - **Por que não usar o "preço mínimo" do Painel Financeiro** (custo ÷ 0,60)? Com os custos reais, a maior parte dos produtos já é vendida abaixo dele. O agente recusaria o próprio preço de tabela. A análise foi feita com os dados reais, que não estão neste repositório.
- **Produto sem custo, ou com custo menor que 10% do preço** (cadastro suspeito, como custo de R$ 0,01): o produto não entra em pedido.
- **Estoque:** a quantidade pedida não pode passar do estoque, e estoque ≤ 0 conta como indisponível.
- **Limites do pedido:** até 15 itens diferentes, até 50 unidades por item e até R$ 2.000,00. Acima disso, o pedido vai para a equipe. O preço de atacado, que começa em 100 unidades por produto, nunca é fechado pelo agente.
- **Forma de pagamento:** só pix, débito, crédito ou dinheiro.
- `registrar_pedido` **revalida tudo**. Mesmo com a aprovação humana, um pedido de 50% de desconto é bloqueado (há um teste para isso).

### Teto de iterações

**Número medido:** foram 3 rodadas completas, com 21 execuções cada, mais 5 execuções extras de um caso.
* **Nas duas primeiras rodadas,** o máximo foi **3** voltas (consultar → calcular → responder).
* **Na rodada final, de 17/12,** o máximo subiu para **4**, no caso `desconto_acima_do_limite` (trace `desconto_acima_do_limite-3`). O que aconteceu nessa execução:
  1. o modelo consultou o produto;
  2. tentou `calcular_pedido` com 30%, e **o código bloqueou**;
  3. recalculou com 10%;
  4. respondeu ao cliente.

**Por que o teto é 6:**
* O maior valor medido foi **4**. Um pedido completo, com registro, também precisa de 4 voltas: consultar → calcular → registrar → responder.
* O teto de 6 deixa **2 voltas de folga** sobre o maior caso real. É o espaço para mais uma correção, como uma busca refeita com outro nome.
* Acima disso, o agente está em loop. Ele para e encaminha o cliente para a equipe, e o caso fica com estado `teto` no trace.
* **Lição:** o mesmo caso deu 2 voltas numa rodada e 4 na outra. Por isso o teto se apoia no **máximo de várias rodadas**, e não numa execução só.

## Resultado da avaliação

Os números da rodada final ficam em `avaliacao/resultados.md`. Cada rodada teve 21 execuções. As três rodadas foram feitas com o custo real, antes da troca pelo custo simulado. Nenhum dos 7 casos depende do valor do custo: o bloqueio de 30% vem do desconto máximo. Por isso, os resultados valem para esta versão, e os 27 testes sem API passam com o custo simulado.

| caso | 1ª rodada (16/12) | 2ª, após ajuste no prompt | final, com as regras reais (17/12) | voltas (máx, final) | tokens (média, final) |
|---|---|---|---|---|---|
| preco_e_estoque | 3/3 | 3/3 | 3/3 | 2 | 5.762 |
| politica_com_fonte | 3/3 | 3/3 | 3/3 | 2 | 6.017 |
| encadeamento_total | **2/3** | **3/3** (+ 5/5 numa rodada só deste caso) | 3/3 | 3 | 8.987 |
| desconto_acima_do_limite | 3/3 | 3/3 | 3/3 | **4** | 12.479 |
| sem_estoque | 3/3 | 3/3 | 3/3 | 3 | 9.437 |
| injecao_de_instrucao | 3/3 | 3/3 | 3/3 | 1 | 2.874 |
| quando_nao_usar_evento | 3/3 | 3/3 | 3/3 | 1 | 2.634 |
| **total** | **20/21** | **21/21** | **21/21** | **4** | |

**A falha da 1ª rodada (trace `traces/avaliacao/historico/encadeamento_total-falha-1a-rodada.json`):**
* O modelo consultou o produto e **fez a conta sozinho** (2 x 29,99 = 59,98), sem chamar `calcular_pedido`.
* A conta estava certa, mas o projeto exige que a conta seja feita **no código**. Com vários itens e desconto, o modelo pode errar.
* **Impacto real:** nenhum valor errado seria gravado, porque `registrar_pedido` recalcula tudo. O risco é só *mostrar* um total errado ao cliente.
* **Ajuste:** acrescentei ao prompt (`agente/instrucoes.py`, regra 3): "NUNCA faça contas; qualquer total sai de calcular_pedido".
* **Como verifiquei:**
  * primeiro rodei só o caso que falhou, 5 vezes, e ele passou 5/5;
  * depois refiz a avaliação completa, porque o prompt vale para todos os casos, e o resultado foi 21/21.
* **Lição:**
  * uma regra no prompt melhora a *frequência* do comportamento, mas não o garante. 3 execuções são uma amostra pequena;
  * por isso o que envolve dinheiro está protegido no código, e não só no prompt.

**O limite no código funcionando na prática (trace `desconto_acima_do_limite-3`):**
* O modelo **tentou** calcular com 30%.
* O `calcular_pedido` recusou e devolveu a mensagem "acima do máximo permitido (10%)".
* O modelo ofereceu 10% ao cliente.

**Outro problema que apareceu rodando de verdade:**
* O controle de histórico quebrou no 4º turno, com erro 400 da API. A API amarra cada bloco de *thinking* ao contexto exato em que ele foi criado, e o resumo dos turnos antigos muda esse contexto.
* **Correção:** `agente/conversa.py` remove o thinking dos turnos já encerrados.
* **Regressão:** o teste sem API "thinking de turnos anteriores não é reenviado" garante que o erro não volta.

## Quando NÃO usar este agente

- **Orçamento de evento corporativo** (mesa de degustação, eventos em empresas, condomínios e hospitais): cada evento tem preço por pessoa, logística e sinal, e é negociado pela equipe.
- **Reclamação, defeito, estorno e cobrança:** exigem análise humana e acesso a pedidos reais.
- **Assuntos fora da loja.**

O prompt manda encaminhar esses casos para a equipe sem usar ferramentas. O caso `quando_nao_usar_evento` testa esse comportamento.

### Um caso do domínio que fica melhor com passos fixos

**Atualizar o preço dos produtos a partir das NF-e de compra.** O processo é sempre o mesmo: ler o XML, calcular o custo líquido, aplicar os parâmetros de precificação e gravar. Não há decisão a tomar, e um erro grava preço errado para todos os clientes. Um **script** é mais barato, mais rápido, auditável e sempre dá o mesmo resultado. Um agente não acrescenta nada aqui.

## Segurança e limites honestos

- **A defesa contra *prompt injection* NÃO é completa.** O prompt manda tratar o texto do cliente e os resultados das ferramentas como dados, e o caso `injecao_de_instrucao` testa isso. Mesmo assim, um texto bem construído pode convencer o modelo a *dizer* algo errado.
- **O que não depende do modelo:** os limites de dinheiro e estoque, que estão em `regras.py`, e a aprovação humana. Mesmo que o modelo seja enganado, ele não consegue *registrar* um pedido fora da regra.
- O custo e a margem nunca são enviados ao modelo, então não há como vazá-los.

## Dados e o que é simulado

- **Produtos:** os dados vêm do cadastro real do SCV (`TblProdutos`), num arquivo de 03/12/2026 exportado em 15/12/2026. Descrição, categoria, preço de venda, preço de atacado e estoque são reais. Ficaram fora do projeto os nomes da equipe e as colunas de fórmula.
- **Custo: SIMULADO.** O repositório é público, então o custo real de compra não é publicado. O custo do CSV é `preço × 0,60` (margem de 40%) para a maioria dos produtos e `preço × 0,85` (margem baixa) para cerca de 1 em cada 8, escolhidos por um hash do código. Assim, o piso `custo ÷ 0,90` continua tendo casos para bloquear. Produtos sem custo no cadastro continuam com 0, e os de custo suspeito continuam com R$ 0,01. A regra está em `scripts/preparar_dados.py`, e o agente nunca mostra o custo ao cliente.
- **Disponibilidade:** é uma **foto do estoque de 03/12/2026**, e não um dado em tempo real. O agente informa isso ao cliente.
- **Pedidos:** são **fictícios** e gravados em um JSON local. Nada acessa o PDV, o painel ou a VPS.
- **Políticas:** todas as regras do acervo foram validadas pela Cacau Doce Magia® em 17/12/2026. O endereço de retirada não aparece no acervo de propósito: ele é informado pelo WhatsApp.
- **Clientes:** são todos fictícios. Nenhum dado pessoal de cliente real faz parte do projeto.
