"""Recuperação: busca nas políticas comerciais (acervo/*.md) e devolve trechos com a origem."""

from agente.recuperador import buscar

COBERTURA_MINIMA = 0.3   # abaixo disso o trecho quase não tem a ver com a pergunta


def buscar_politicas(consulta):
    """Ferramenta de RECUPERAÇÃO: devolve até 4 trechos, cada um com documento e seção."""
    trechos = [t for t in buscar(consulta) if t["cobertura"] >= COBERTURA_MINIMA]
    if not trechos:
        return {"aviso": f"Nada encontrado nas políticas para '{consulta}'. Tente outras palavras "
                         "uma vez; se não achar, diga ao cliente que essa informação não consta nas "
                         "políticas e que a equipe vai confirmar. Não cite fonte."}
    return {"trechos": [{"fonte": f"{t['documento']} › {t['secao']}", "texto": t["texto"]} for t in trechos]}
