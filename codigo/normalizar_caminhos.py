"""Normaliza caminhos de sistemas autônomos presentes nos JSONs da RIPEstat."""
from __future__ import annotations

import argparse
import json
import re
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from .comum import carregar_configuracao, raiz_projeto

EXPRESSAO_ASN = re.compile(r"\d+")
COLUNAS_SAIDA = [
    "asn_alvo",
    "prefixo",
    "id_fonte",
    "caminho",
    "comprimento_caminho",
    "asn_origem",
    "asn_provedor_direto",
    "asns_intermediarios",
]


def normalizar_caminho_as(caminho_bruto: Iterable[object]) -> list[int]:
    caminho_normalizado: list[int] = []

    for elemento in caminho_bruto:
        texto = str(elemento)
        if any(simbolo in texto for simbolo in ("{", "}", "(", ")", "[", "]")):
            return []

        correspondencias = EXPRESSAO_ASN.findall(texto)
        if len(correspondencias) != 1:
            return []

        asn = int(correspondencias[0])
        if not caminho_normalizado or caminho_normalizado[-1] != asn:
            caminho_normalizado.append(asn)

    return caminho_normalizado


def registros_do_conteudo(
    conteudo: dict,
    asn_alvo: int,
    desconsiderar_primeiro_asn_no_comprimento: bool,
) -> list[dict]:
    linhas: list[dict] = []
    registros = conteudo.get("data", {}).get("bgp_state", [])

    for registro in registros:
        caminho = normalizar_caminho_as(registro.get("path", []))
        if not caminho or caminho[-1] != asn_alvo:
            continue

        comprimento = len(caminho)
        if desconsiderar_primeiro_asn_no_comprimento and comprimento > 1:
            comprimento -= 1

        asn_origem = caminho[-1]
        asn_provedor = caminho[-2] if len(caminho) >= 2 else None
        intermediarios = caminho[:-1]

        linhas.append(
            {
                "asn_alvo": asn_alvo,
                "prefixo": registro.get("target_prefix") or registro.get("prefix"),
                "id_fonte": registro.get("source_id"),
                "caminho": " ".join(map(str, caminho)),
                "comprimento_caminho": comprimento,
                "asn_origem": asn_origem,
                "asn_provedor_direto": asn_provedor,
                "asns_intermediarios": " ".join(map(str, intermediarios)),
            }
        )

    return linhas


def normalizar(caminho_configuracao: str | None = None) -> Path:
    configuracao = carregar_configuracao(caminho_configuracao)
    raiz = raiz_projeto()
    diretorio_brutos = raiz / configuracao["caminhos"]["brutos"]
    diretorio_processados = raiz / configuracao["caminhos"]["processados"]
    diretorio_processados.mkdir(parents=True, exist_ok=True)

    desconsiderar_primeiro = configuracao["analise"].get(
        "desconsiderar_primeiro_asn_no_comprimento",
        False,
    )

    linhas: list[dict] = []
    for asn in configuracao["projeto"]["asns_alvo"]:
        candidatos = sorted(diretorio_brutos.glob(f"estado_bgp_AS{asn}_*.json"))
        if not candidatos:
            continue

        with candidatos[-1].open("r", encoding="utf-8") as arquivo:
            conteudo = json.load(arquivo)

        linhas.extend(registros_do_conteudo(conteudo, asn, desconsiderar_primeiro))

    tabela = pd.DataFrame(linhas, columns=COLUNAS_SAIDA)
    caminho_saida = diretorio_processados / "caminhos_bgp_normalizados.csv"
    tabela.to_csv(caminho_saida, index=False)
    print(f"Foram gravadas {len(tabela)} observações normalizadas em {caminho_saida}")
    return caminho_saida


def principal() -> None:
    analisador = argparse.ArgumentParser(description=__doc__)
    analisador.add_argument("--configuracao")
    argumentos = analisador.parse_args()
    normalizar(argumentos.configuracao)


if __name__ == "__main__":
    principal()
