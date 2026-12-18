"""Recuperador simples do acervo da Cacau Doce Magia® (reaproveitado da Aula 8).

Busca por palavras (BM25), sem embeddings e sem dependências extras. Cada trecho do
acervo é uma seção (## ...) de um documento em acervo/*.md.
"""

import contextlib
import math
import re
import unicodedata
from pathlib import Path

PASTA_ACERVO = Path(__file__).resolve().parent.parent / "acervo"

# Palavras que aparecem em quase toda frase e não ajudam a achar nada.
PALAVRAS_COMUNS = {
    "a", "o", "as", "os", "um", "uma", "de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas",
    "e", "ou", "que", "se", "por", "para", "com", "sem", "ao", "aos", "eu", "me", "meu", "minha",
    "quero", "posso", "pode", "qual", "quais", "quanto", "quantos", "como", "ja", "foi", "ser", "tem",
    "ter", "esta", "estao", "mais", "muito", "isso", "esse", "essa", "sobre",
}


def normalizar(texto):
    """Minúsculas, sem acento, só palavras: 'Reembolso!' e 'reembolso' viram a mesma coisa."""
    sem_acento = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", sem_acento)


def palavras_da_consulta(texto):
    return [p for p in normalizar(texto) if p not in PALAVRAS_COMUNS]


def carregar_acervo_arquivo(arquivo):
    """Lê um documento .md e devolve os seus trechos (um por seção ##)."""
    trechos, documento, secao, linhas = [], None, None, []
    for linha in Path(arquivo).read_text(encoding="utf-8").splitlines() + ["## fim"]:
        if linha.startswith("# "):
            documento = re.sub(r"\s*\(.*?\)\s*$", "", linha[2:]).strip()
        elif linha.startswith("## "):
            if secao and linhas:
                trechos.append({"documento": documento, "secao": secao, "texto": " ".join(linhas)})
            secao, linhas = linha[3:].strip(), []
        elif linha.strip():
            linhas.append(linha.strip())
    return trechos


def carregar_acervo(pasta=PASTA_ACERVO):
    """Lê acervo/*.md e devolve uma lista de trechos: documento, seção e texto."""
    return [t for arquivo in sorted(Path(pasta).glob("*.md")) for t in carregar_acervo_arquivo(arquivo)]


ACERVO = carregar_acervo()


def _indexar():
    global _PALAVRAS_POR_TRECHO, _TAMANHO_MEDIO
    _PALAVRAS_POR_TRECHO = [normalizar(t["secao"] + " " + t["texto"]) for t in ACERVO]
    _TAMANHO_MEDIO = sum(len(p) for p in _PALAVRAS_POR_TRECHO) / len(_PALAVRAS_POR_TRECHO)


_indexar()


@contextlib.contextmanager
def documento_extra(caminho):
    """Só para a avaliação: põe um documento a mais no acervo e tira ao sair.

    Usado pelo caso de prompt injection, que planta uma instrução escondida num documento
    (avaliacao/documentos/). O acervo de verdade, em acervo/, nunca é alterado.
    """
    extras = carregar_acervo_arquivo(caminho)
    ACERVO.extend(extras)
    _indexar()
    try:
        yield extras
    finally:
        for trecho in extras:
            ACERVO.remove(trecho)
        _indexar()


def _frequencia_nos_trechos(palavra):
    return sum(1 for palavras in _PALAVRAS_POR_TRECHO if palavra in palavras)


def buscar(consulta, quantidade=4):
    """Devolve os melhores trechos para a consulta, com a cobertura de cada um.

    cobertura = fração das palavras da consulta que aparecem no trecho (0 a 1).
    Só entram trechos que tenham pelo menos uma palavra da consulta.
    """
    palavras = palavras_da_consulta(consulta)
    if not palavras:
        return []
    achados = []
    for trecho, do_trecho in zip(ACERVO, _PALAVRAS_POR_TRECHO):
        pontos = 0.0
        for palavra in set(palavras):
            vezes = do_trecho.count(palavra)
            if vezes == 0:
                continue
            raridade = math.log(1 + (len(ACERVO) - _frequencia_nos_trechos(palavra) + 0.5)
                                / (_frequencia_nos_trechos(palavra) + 0.5))
            tamanho = 1 - 0.75 + 0.75 * len(do_trecho) / _TAMANHO_MEDIO
            pontos += raridade * vezes * 2.5 / (vezes + 1.5 * tamanho)
        if pontos > 0:
            cobertura = len({p for p in palavras if p in do_trecho}) / len(set(palavras))
            achados.append((pontos, {**trecho, "cobertura": round(cobertura, 2)}))
    achados.sort(key=lambda par: par[0], reverse=True)
    return [trecho for _, trecho in achados[:quantidade]]
