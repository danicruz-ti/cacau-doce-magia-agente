"""Configuração única do módulo: o modelo e o cliente da API."""

import os
from pathlib import Path

import anthropic
from dotenv import load_dotenv

# Para trocar de modelo, mude só esta linha.
MODELO = "claude-haiku-5-5"

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")


def criar_cliente():
    """Cria o cliente da API usando a chave que está no arquivo .env."""
    if not os.getenv("ANTHROPIC_API_KEY"):
        # o .env pode ter sido criado ou salvo depois do primeiro import: leio de novo
        load_dotenv(RAIZ / ".env", override=True)
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError(
            "Não encontrei a chave. Copie o .env.exemplo para .env, na raiz do projeto, "
            "e preencha ANTHROPIC_API_KEY."
        )
    return anthropic.Anthropic()
