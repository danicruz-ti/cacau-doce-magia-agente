"""Trace de um atendimento: o registro do que o agente fez, volta por volta.

Cada linha é um dicionário comum, para você imprimir, salvar em arquivo ou conferir em um teste.
"""

import json
import uuid
from pathlib import Path


class Trace:
    """Guarda os eventos de UMA execução do agente, todos com o mesmo identificador."""

    def __init__(self, pergunta="", modelo="", trace_id=None):
        self.trace_id = trace_id or uuid.uuid4().hex[:8]
        self.pergunta = pergunta
        self.modelo = modelo
        self.eventos = []
        self.estado_final = None          # "concluiu", "teto", "cortada" ou "recusada"
        self.historico_final = None       # só é preenchido quando dá errado

    def registrar(self, **campos):
        self.eventos.append(campos)

    def ferramentas(self):
        """Os nomes das ferramentas pedidas, na ordem."""
        return [e["ferramenta"] for e in self.eventos if e.get("ferramenta")]

    def uso(self):
        """Tokens somados de todas as chamadas ao modelo nesta execução."""
        chamadas = [e for e in self.eventos if e["tipo"] == "modelo"]
        return {"chamadas_ao_modelo": len(chamadas),
                "tokens_entrada": sum(e["tokens_entrada"] for e in chamadas),
                "tokens_saida": sum(e["tokens_saida"] for e in chamadas)}

    def voltas(self):
        return max((e["volta"] for e in self.eventos), default=0)

    def mostrar(self, largura=70):
        """Imprime o trace como uma tabela fácil de ler."""
        print(f"trace {self.trace_id} · modelo {self.modelo}")
        print(f"pergunta: {self.pergunta}")
        print(f"{'volta':<6}{'entrada':>8}{'saída':>7}{'tempo':>7}  o que aconteceu")
        for e in self.eventos:
            if e["tipo"] == "modelo":
                o_que = "PEDIU ferramenta" if e["pediu"] else "RESPONDEU e parou"
                print(f"{e['volta']:<6}{e['tokens_entrada']:>8}{e['tokens_saida']:>7}{e['segundos']:>6.1f}s  {o_que}")
            else:
                argumentos = json.dumps(e["argumentos"], ensure_ascii=False)
                aprovacao = "" if e["aprovacao"] is None else f" · aprovação: {e['aprovacao']}"
                print(f"{'':<30}{e['ferramenta']}({argumentos[:largura]}){aprovacao}")
                print(f"{'':<30}  devolveu {e['tamanho_resultado']} tokens: {e['resultado'][:largura]}...")
        uso = self.uso()
        print(f"estado final: {self.estado_final} · {uso['chamadas_ao_modelo']} chamadas · "
              f"{uso['tokens_entrada']} tokens de entrada · {uso['tokens_saida']} de saída")

    def salvar(self, caminho):
        """Grava o trace em um arquivo .json (é o que vai na pasta traces/ do projeto)."""
        dados = {"trace_id": self.trace_id, "modelo": self.modelo, "pergunta": self.pergunta,
                 "estado_final": self.estado_final, "uso": self.uso(), "eventos": self.eventos,
                 "historico_final": self.historico_final}
        caminho = Path(caminho)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
