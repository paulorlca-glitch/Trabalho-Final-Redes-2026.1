"""Coleta estados BGP históricos por meio da API RIPEstat.

Exemplos:
    python -m codigo.coletar_ripe
    python -m codigo.coletar_ripe --data-hora 2026-07-16T16:00:00Z
"""
from __future__ import annotations

import argparse
import re
import time
from typing import Any

import requests

from .comum import carregar_configuracao, criar_diretorios, gravar_json, raiz_projeto

URL_BASE = "https://stat.ripe.net/data"


class ErroRipeStat(RuntimeError):
    """Resposta inválida ou falha na API RIPEstat."""


def buscar_endpoint(endpoint: str, parametros: dict[str, Any], tentativas: int = 3) -> dict[str, Any]:
    url = f"{URL_BASE}/{endpoint}/data.json"
    ultimo_erro: Exception | None = None

    for tentativa in range(1, tentativas + 1):
        try:
            resposta = requests.get(url, params=parametros, timeout=60)
            resposta.raise_for_status()
            conteudo = resposta.json()
            if conteudo.get("status") != "ok":
                raise ErroRipeStat(
                    f"A RIPEstat retornou status={conteudo.get('status')}: {conteudo}"
                )
            return conteudo
        except (requests.RequestException, ValueError, ErroRipeStat) as erro:
            ultimo_erro = erro
            if tentativa < tentativas:
                time.sleep(2**tentativa)

    raise ErroRipeStat(
        f"Não foi possível consultar {endpoint} com os parâmetros {parametros}: {ultimo_erro}"
    )


def formatar_data_hora_para_arquivo(data_hora: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "", data_hora)


def coletar(caminho_configuracao: str | None = None, data_hora: str | None = None) -> None:
    configuracao = carregar_configuracao(caminho_configuracao)
    criar_diretorios(configuracao)

    raiz = raiz_projeto()
    diretorio_brutos = raiz / configuracao["caminhos"]["brutos"]
    retrato = data_hora or configuracao["projeto"]["data_hora_retrato"]
    trecho_data_hora = formatar_data_hora_para_arquivo(retrato)

    for asn in configuracao["projeto"]["asns_alvo"]:
        recurso = f"AS{asn}"
        estado_bgp = buscar_endpoint(
            "bgp-state",
            {"resource": recurso, "timestamp": retrato},
        )
        caminho_saida = diretorio_brutos / f"estado_bgp_AS{asn}_{trecho_data_hora}.json"
        gravar_json(caminho_saida, estado_bgp)

    print(f"Respostas da RIPEstat salvas em {diretorio_brutos}")


def principal() -> None:
    analisador = argparse.ArgumentParser(description=__doc__)
    analisador.add_argument("--configuracao", help="Caminho para o arquivo YAML de configuração")
    analisador.add_argument(
        "--data-hora",
        help="Data e hora ISO alinhada a um retrato RIB do RIPE RIS",
    )
    argumentos = analisador.parse_args()
    coletar(argumentos.configuracao, argumentos.data_hora)


if __name__ == "__main__":
    principal()
