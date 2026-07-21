"""Calcula métricas de caminhos BGP e relações entre sistemas autônomos."""
from __future__ import annotations

import argparse
from collections import Counter

import pandas as pd

from .comum import carregar_configuracao, raiz_projeto, validar_colunas

COLUNAS_SNAPSHOT = {
    "asn",
    "categoria",
    "prefixos_anunciados",
    "quantidade_enderecos_ipv4",
    "comprimento_medio_caminho_as",
}
COLUNAS_RELACOES = {
    "asn_cliente",
    "asn_provedor",
    "pais_provedor",
    "escopo",
}
COLUNAS_CAMINHOS = {
    "asn_alvo",
    "prefixo",
    "caminho",
    "comprimento_caminho",
    "asn_provedor_direto",
    "asns_intermediarios",
}


def calcular_concentracao(valores: pd.Series, quantidade_top: int = 5) -> tuple[float, float, float]:
    contagens = valores.dropna().astype(str).value_counts()
    total = contagens.sum()
    if total == 0:
        return 0.0, 0.0, 0.0

    participacoes = contagens / total
    participacao_primeiro = float(participacoes.iloc[0])
    participacao_top = float(participacoes.head(quantidade_top).sum())
    hhi = float((participacoes**2).sum())
    return participacao_primeiro, participacao_top, hhi


def calcular_metricas_caminhos(
    caminhos: pd.DataFrame,
    quantidade_top: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    resumos: list[dict] = []
    frequencias_intermediarios: list[dict] = []

    for asn, grupo in caminhos.groupby("asn_alvo"):
        caminhos_unicos = grupo.drop_duplicates(subset=["prefixo", "caminho"])
        participacao_primeiro, participacao_top, hhi = calcular_concentracao(
            caminhos_unicos["asn_provedor_direto"],
            quantidade_top,
        )

        resumos.append(
            {
                "asn": int(asn),
                "observacoes": len(grupo),
                "prefixos_unicos": grupo["prefixo"].nunique(),
                "caminhos_unicos": caminhos_unicos["caminho"].nunique(),
                "comprimento_medio_caminho": caminhos_unicos["comprimento_caminho"].mean(),
                "comprimento_mediano_caminho": caminhos_unicos["comprimento_caminho"].median(),
                "quantidade_provedores_diretos": caminhos_unicos["asn_provedor_direto"].nunique(),
                "participacao_maior_provedor": participacao_primeiro,
                f"participacao_top_{quantidade_top}_provedores": participacao_top,
                "hhi_provedores": hhi,
            }
        )

        contador: Counter[int] = Counter()
        for texto in caminhos_unicos["asns_intermediarios"].fillna(""):
            contador.update({int(valor) for valor in str(texto).split() if valor})

        denominador = max(len(caminhos_unicos), 1)
        for asn_intermediario, quantidade in contador.most_common():
            frequencias_intermediarios.append(
                {
                    "asn_alvo": int(asn),
                    "asn_intermediario": asn_intermediario,
                    "caminhos_com_asn": quantidade,
                    "fracao_presenca_nos_caminhos": quantidade / denominador,
                }
            )

    return pd.DataFrame(resumos), pd.DataFrame(frequencias_intermediarios)


def calcular_metricas_referencia(caminho_configuracao: str | None = None) -> None:
    configuracao = carregar_configuracao(caminho_configuracao)
    raiz = raiz_projeto()
    diretorio_referencia = raiz / configuracao["caminhos"]["referencia"]
    diretorio_processados = raiz / configuracao["caminhos"]["processados"]
    diretorio_processados.mkdir(parents=True, exist_ok=True)

    caminho_snapshot = diretorio_referencia / "snapshot_asn.csv"
    caminho_relacoes = diretorio_referencia / "relacoes_provedores.csv"
    snapshot = pd.read_csv(caminho_snapshot)
    relacoes = pd.read_csv(caminho_relacoes)

    validar_colunas(caminho_snapshot.name, set(snapshot.columns), COLUNAS_SNAPSHOT)
    validar_colunas(caminho_relacoes.name, set(relacoes.columns), COLUNAS_RELACOES)

    operadores = snapshot[snapshot["categoria"] == "operador"].copy()
    externas = relacoes[relacoes["escopo"] == "externo"].copy()

    metricas_relacoes: list[dict] = []
    for asn_cliente, grupo in externas.groupby("asn_cliente"):
        quantidade = grupo["asn_provedor"].nunique()
        participacoes = (
            pd.Series([1 / quantidade] * quantidade)
            if quantidade
            else pd.Series(dtype=float)
        )
        metricas_relacoes.append(
            {
                "asn": int(asn_cliente),
                "provedores_externos_diretos": quantidade,
                "fracao_provedores_estrangeiros": float((grupo["pais_provedor"] != "HT").mean()),
                "participacao_maior_relacao": float(participacoes.max()) if quantidade else 0.0,
                "cobertura_top_5_relacoes": float(participacoes.nlargest(5).sum()) if quantidade else 0.0,
                "hhi_relacoes": float((participacoes**2).sum()) if quantidade else 0.0,
            }
        )

    tabela_metricas_relacoes = pd.DataFrame(metricas_relacoes)
    resumo = operadores.merge(tabela_metricas_relacoes, on="asn", how="left")
    resumo.to_csv(diretorio_processados / "resumo_metricas_referencia.csv", index=False)

    participacao_paises = (
        externas.groupby("pais_provedor")
        .size()
        .rename("quantidade_relacoes")
        .reset_index()
    )
    total_relacoes = participacao_paises["quantidade_relacoes"].sum()
    participacao_paises["participacao_relacoes"] = (
        participacao_paises["quantidade_relacoes"] / total_relacoes
        if total_relacoes
        else 0.0
    )
    participacao_paises.to_csv(
        diretorio_processados / "participacao_paises_provedores_externos.csv",
        index=False,
    )

    contagem_provedores = externas["asn_provedor"].value_counts(normalize=True)
    metricas_agregadas = pd.DataFrame(
        [
            {
                "quantidade_asns_operadores": operadores["asn"].nunique(),
                "total_prefixos_anunciados": int(operadores["prefixos_anunciados"].sum()),
                "total_enderecos_ipv4": int(operadores["quantidade_enderecos_ipv4"].sum()),
                "media_nao_ponderada_caminho_as": operadores["comprimento_medio_caminho_as"].mean(),
                "quantidade_relacoes_externas": len(externas),
                "provedores_externos_unicos": externas["asn_provedor"].nunique(),
                "fracao_relacoes_estrangeiras": float((externas["pais_provedor"] != "HT").mean())
                if len(externas)
                else 0.0,
                "participacao_agregada_maior_relacao": float(contagem_provedores.iloc[0])
                if len(contagem_provedores)
                else 0.0,
                "cobertura_agregada_top_5": float(contagem_provedores.head(5).sum()),
                "hhi_agregado_relacoes": float((contagem_provedores**2).sum()),
            }
        ]
    )
    metricas_agregadas.to_csv(
        diretorio_processados / "metricas_agregadas_referencia.csv",
        index=False,
    )
    print(f"Métricas de referência gravadas em {diretorio_processados}")


def calcular_metricas_ripe(caminho_configuracao: str | None = None) -> None:
    configuracao = carregar_configuracao(caminho_configuracao)
    raiz = raiz_projeto()
    diretorio_processados = raiz / configuracao["caminhos"]["processados"]
    caminho_caminhos = diretorio_processados / "caminhos_bgp_normalizados.csv"

    if not caminho_caminhos.exists():
        raise FileNotFoundError(
            "Execute primeiro: python -m codigo.normalizar_caminhos"
        )

    caminhos = pd.read_csv(caminho_caminhos)
    validar_colunas(caminho_caminhos.name, set(caminhos.columns), COLUNAS_CAMINHOS)

    resumo, intermediarios = calcular_metricas_caminhos(
        caminhos,
        configuracao["analise"]["quantidade_top"],
    )
    resumo.to_csv(diretorio_processados / "metricas_caminhos_ripe.csv", index=False)
    intermediarios.to_csv(
        diretorio_processados / "frequencia_asns_intermediarios_ripe.csv",
        index=False,
    )
    print("Métricas dos caminhos RIPE geradas")


def principal() -> None:
    analisador = argparse.ArgumentParser(description=__doc__)
    analisador.add_argument("--configuracao")
    analisador.add_argument(
        "--modo",
        choices=["referencia", "ripe"],
        default="referencia",
    )
    argumentos = analisador.parse_args()

    if argumentos.modo == "referencia":
        calcular_metricas_referencia(argumentos.configuracao)
    else:
        calcular_metricas_ripe(argumentos.configuracao)


if __name__ == "__main__":
    principal()
