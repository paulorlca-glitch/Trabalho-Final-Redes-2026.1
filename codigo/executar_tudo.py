"""Executa o pipeline completo da análise.

Sem opções, usa os dados fixos da pasta dados/referencia. A opção --com-ripe
coleta um estado BGP, normaliza os caminhos e calcula métricas adicionais.
"""
from __future__ import annotations

import argparse

from .coletar_ripe import coletar
from .figuras import gerar
from .metricas import calcular_metricas_referencia, calcular_metricas_ripe
from .normalizar_caminhos import normalizar


def principal() -> None:
    analisador = argparse.ArgumentParser(description=__doc__)
    analisador.add_argument("--configuracao")
    analisador.add_argument("--com-ripe", action="store_true")
    analisador.add_argument("--data-hora")
    argumentos = analisador.parse_args()

    calcular_metricas_referencia(argumentos.configuracao)
    gerar(argumentos.configuracao)

    if argumentos.com_ripe:
        coletar(argumentos.configuracao, argumentos.data_hora)
        normalizar(argumentos.configuracao)
        calcular_metricas_ripe(argumentos.configuracao)


if __name__ == "__main__":
    principal()
