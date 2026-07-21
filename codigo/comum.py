"""Funções compartilhadas pelo projeto."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml


NOME_CONFIGURACAO_PADRAO = "configuracao.yaml"


def raiz_projeto() -> Path:
    return Path(__file__).resolve().parents[1]


def carregar_configuracao(caminho: str | Path | None = None) -> dict[str, Any]:
    caminho_configuracao = Path(caminho) if caminho else raiz_projeto() / NOME_CONFIGURACAO_PADRAO
    with caminho_configuracao.open("r", encoding="utf-8") as arquivo:
        configuracao = yaml.safe_load(arquivo)

    if not isinstance(configuracao, dict):
        raise ValueError("O arquivo de configuração está vazio ou possui formato inválido.")
    return configuracao


def criar_diretorios(configuracao: dict[str, Any]) -> None:
    raiz = raiz_projeto()
    for caminho_relativo in configuracao["caminhos"].values():
        (raiz / caminho_relativo).mkdir(parents=True, exist_ok=True)


def gravar_json(caminho: Path, conteudo: Any) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8") as arquivo:
        json.dump(conteudo, arquivo, ensure_ascii=False, indent=2)


def validar_colunas(nome_arquivo: str, colunas_encontradas: set[str], colunas_obrigatorias: set[str]) -> None:
    ausentes = colunas_obrigatorias - colunas_encontradas
    if ausentes:
        lista = ", ".join(sorted(ausentes))
        raise ValueError(f"O arquivo {nome_arquivo} não possui as colunas obrigatórias: {lista}")
