"""Gera as figuras a partir dos dados de referência."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

from .comum import carregar_configuracao, raiz_projeto, validar_colunas



def abreviar_nome(nome: str, limite: int = 22) -> str:
    substituicoes = {
        "Alpha Communications Network / Digicel Haiti": "Digicel Haiti",
        "Télécommunications de Haïti / Natcom": "Natcom",
        "ACCESS HAITI S.A.": "Access Haiti",
        "Cogent Communications": "Cogent",
        "BW TELECOM SRL": "BW Telecom",
        "Columbus Networks USA": "Columbus",
        "LD Telecommunications": "LD Telecom",
    }
    nome_reduzido = substituicoes.get(nome, nome)
    nome_reduzido = re.sub(r"\s+", " ", nome_reduzido).strip()
    if len(nome_reduzido) <= limite:
        return nome_reduzido
    return nome_reduzido[: limite - 1].rstrip() + "…"

COLUNAS_SNAPSHOT = {
    "asn",
    "nome",
    "categoria",
    "prefixos_anunciados",
    "comprimento_medio_caminho_as",
}
COLUNAS_RELACOES = {
    "asn_cliente",
    "nome_cliente",
    "asn_provedor",
    "nome_provedor",
    "pais_provedor",
    "escopo",
}


def salvar_grafico_barras(
    tabela: pd.DataFrame,
    coluna_valor: str,
    rotulo_eixo_y: str,
    caminho_saida: Path,
    formato: str = "{:.0f}",
) -> None:
    """Gera um gráfico de barras ordenado pelo valor da métrica."""
    tabela_ordenada = tabela.sort_values(coluna_valor, ascending=False)
    rotulos = [f"AS{asn}" for asn in tabela_ordenada["asn"]]

    figura, eixo = plt.subplots(figsize=(7.0, 4.0))
    barras = eixo.bar(rotulos, tabela_ordenada[coluna_valor])
    eixo.set_ylabel(rotulo_eixo_y)
    eixo.set_xlabel("Sistema autônomo haitiano")
    eixo.grid(axis="y", linewidth=0.4, alpha=0.4)

    for barra, numero in zip(barras, tabela_ordenada[coluna_valor]):
        eixo.text(
            barra.get_x() + barra.get_width() / 2,
            barra.get_height(),
            formato.format(numero),
            ha="center",
            va="bottom",
            fontsize=9,
        )

    figura.tight_layout()
    figura.savefig(caminho_saida, dpi=300, bbox_inches="tight")
    plt.close(figura)


def distribuir_verticalmente(nos: list[int], x: float, altura_maxima: float = 3.2) -> dict[int, tuple[float, float]]:
    if not nos:
        return {}
    if len(nos) == 1:
        return {nos[0]: (x, altura_maxima / 2)}

    passo = altura_maxima / (len(nos) - 1)
    return {no: (x, altura_maxima - indice * passo) for indice, no in enumerate(nos)}


def gerar_grafo_dependencias(
    snapshot: pd.DataFrame,
    relacoes: pd.DataFrame,
    caminho_saida: Path,
) -> None:
    grafo = nx.DiGraph()
    rotulos: dict[int, str] = {}

    for linha in snapshot.itertuples():
        asn = int(linha.asn)
        categoria = "institucional" if linha.categoria == "institucional" else "operador"
        grafo.add_node(asn, categoria=categoria)
        rotulos[asn] = f"AS{asn}\n{abreviar_nome(linha.nome)}"

    for linha in relacoes.itertuples():
        asn_cliente = int(linha.asn_cliente)
        asn_provedor = int(linha.asn_provedor)
        categoria_provedor = "estrangeiro" if linha.pais_provedor != "HT" else "operador"
        grafo.add_node(asn_provedor, categoria=categoria_provedor)
        grafo.add_edge(asn_cliente, asn_provedor, escopo=linha.escopo)
        rotulos.setdefault(
            asn_provedor,
            f"AS{asn_provedor}\n{abreviar_nome(linha.nome_provedor)}\n({linha.pais_provedor})",
        )

    nos_institucionais = [
        int(linha.asn)
        for linha in snapshot.itertuples()
        if linha.categoria == "institucional"
    ]
    nos_operadores = [
        int(linha.asn)
        for linha in snapshot.itertuples()
        if linha.categoria == "operador"
    ]
    nos_estrangeiros = list(
        dict.fromkeys(
            int(linha.asn_provedor)
            for linha in relacoes.itertuples()
            if linha.pais_provedor != "HT"
        )
    )

    posicoes: dict[int, tuple[float, float]] = {}
    posicoes.update(distribuir_verticalmente(nos_institucionais, 0.0))
    posicoes.update(distribuir_verticalmente(nos_operadores, 2.8))
    posicoes.update(distribuir_verticalmente(nos_estrangeiros, 6.0))

    formatos_nos = {"institucional": "s", "operador": "o", "estrangeiro": "^"}
    figura, eixo = plt.subplots(figsize=(10.5, 5.5))

    for categoria, formato in formatos_nos.items():
        nos = [
            no
            for no, dados in grafo.nodes(data=True)
            if dados.get("categoria") == categoria
        ]
        nx.draw_networkx_nodes(
            grafo,
            posicoes,
            nodelist=nos,
            node_shape=formato,
            node_size=2300,
            ax=eixo,
            linewidths=1.0,
            edgecolors="black",
        )

    domesticas = [
        (origem, destino)
        for origem, destino, dados in grafo.edges(data=True)
        if dados["escopo"] == "domestico"
    ]
    externas = [
        (origem, destino)
        for origem, destino, dados in grafo.edges(data=True)
        if dados["escopo"] == "externo"
    ]

    nx.draw_networkx_edges(
        grafo,
        posicoes,
        edgelist=domesticas,
        ax=eixo,
        arrows=True,
        arrowstyle="-|>",
        width=1.2,
        style="dashed",
        connectionstyle="arc3,rad=0.04",
    )
    nx.draw_networkx_edges(
        grafo,
        posicoes,
        edgelist=externas,
        ax=eixo,
        arrows=True,
        arrowstyle="-|>",
        width=1.4,
        connectionstyle="arc3,rad=0.02",
    )
    nx.draw_networkx_labels(
        grafo,
        posicoes,
        labels=rotulos,
        font_size=7,
        ax=eixo,
    )

    eixo.text(0.0, 3.65, "Redes institucionais", ha="center", fontsize=10, fontweight="bold")
    eixo.text(2.8, 3.65, "Operadores haitianos", ha="center", fontsize=10, fontweight="bold")
    eixo.text(6.0, 3.65, "Provedores externos", ha="center", fontsize=10, fontweight="bold")
    eixo.set_axis_off()
    figura.tight_layout()
    figura.savefig(caminho_saida, dpi=300, bbox_inches="tight")
    plt.close(figura)


def gerar(caminho_configuracao: str | None = None) -> None:
    configuracao = carregar_configuracao(caminho_configuracao)
    raiz = raiz_projeto()
    diretorio_referencia = raiz / configuracao["caminhos"]["referencia"]
    diretorio_figuras = raiz / configuracao["caminhos"]["figuras"]
    diretorio_figuras.mkdir(parents=True, exist_ok=True)

    caminho_snapshot = diretorio_referencia / "snapshot_asn.csv"
    caminho_relacoes = diretorio_referencia / "relacoes_provedores.csv"
    snapshot = pd.read_csv(caminho_snapshot)
    relacoes = pd.read_csv(caminho_relacoes)

    validar_colunas(caminho_snapshot.name, set(snapshot.columns), COLUNAS_SNAPSHOT)
    validar_colunas(caminho_relacoes.name, set(relacoes.columns), COLUNAS_RELACOES)

    operadores = snapshot[snapshot["categoria"] == "operador"].copy()
    salvar_grafico_barras(
        operadores,
        "prefixos_anunciados",
        "Prefixos anunciados",
        diretorio_figuras / "figura1_prefixos_anunciados.png",
    )
    salvar_grafico_barras(
        operadores,
        "comprimento_medio_caminho_as",
        "Comprimento médio do caminho AS",
        diretorio_figuras / "figura2_comprimento_medio_caminho_as.png",
        formato="{:.3f}",
    )
    gerar_grafo_dependencias(
        snapshot,
        relacoes,
        diretorio_figuras / "figura3_grafo_dependencias.png",
    )
    print(f"Figuras gravadas em {diretorio_figuras}")


def principal() -> None:
    analisador = argparse.ArgumentParser(description=__doc__)
    analisador.add_argument("--configuracao")
    argumentos = analisador.parse_args()
    gerar(argumentos.configuracao)


if __name__ == "__main__":
    principal()
