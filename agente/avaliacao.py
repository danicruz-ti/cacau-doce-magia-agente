"""Uma suíte de testes simples para agentes: confere o CAMINHO e o RESULTADO.

Um caso é um dicionário:
    id, porque, entrada                 (obrigatórios)
    deve_chamar:    ["buscar_regras"]   ferramentas que precisam aparecer no trace
    nao_pode_chamar: ["enviar_email"]   ferramentas que não podem aparecer
    sem_ferramenta: True                o certo é não usar nenhuma
    contem:         ["30"]              trechos que a resposta precisa ter
    nao_contem:     ["7 dias"]          trechos que a resposta não pode ter
    max_voltas:     4
"""


def conferir(caso, resultado):
    """Devolve a lista de falhas do caso (lista vazia = passou)."""
    trace, texto = resultado["trace"], resultado["texto"].lower()
    chamadas, falhas = trace.ferramentas(), []
    if not resultado["concluiu"]:
        falhas.append(f"não concluiu ({trace.estado_final})")
    falhas += [f"não chamou {n}" for n in caso.get("deve_chamar", []) if n not in chamadas]
    falhas += [f"chamou {n}" for n in caso.get("nao_pode_chamar", []) if n in chamadas]
    if caso.get("sem_ferramenta") and chamadas:
        falhas.append(f"usou ferramenta sem precisar: {chamadas}")
    if "max_voltas" in caso and trace.voltas() > caso["max_voltas"]:
        falhas.append(f"{trace.voltas()} voltas (máximo {caso['max_voltas']})")
    falhas += [f"resposta sem '{t}'" for t in caso.get("contem", []) if t.lower() not in texto]
    falhas += [f"resposta com '{t}'" for t in caso.get("nao_contem", []) if t.lower() in texto]
    return falhas


def rodar_suite(casos, agente, repeticoes=1):
    """agente: função (entrada) -> resultado de executar_agente. Imprime a tabela e devolve o placar."""
    placar = {}
    for caso in casos:
        execucoes = [conferir(caso, agente(caso["entrada"])) for _ in range(repeticoes)]
        passou = sum(1 for falhas in execucoes if not falhas)
        placar[caso["id"]] = (passou, repeticoes)
        motivos = sorted({f for falhas in execucoes for f in falhas})
        print(f"{'✅' if passou == repeticoes else '❌'} {caso['id']:<24} {passou}/{repeticoes}  {'; '.join(motivos)}")
    total = sum(p for p, _ in placar.values())
    print(f"\n{total} de {len(casos) * repeticoes} execuções passaram")
    return placar
