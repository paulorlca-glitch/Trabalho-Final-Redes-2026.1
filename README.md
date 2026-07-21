# Análise BGP do Haiti

Programa em Python usado para calcular métricas e gerar figuras sobre a dependência de provedores externos na Internet do Haiti.

## Instalação

```bash 
python -m venv .venv
```

No Windows:

```bash
.venv\Scripts\activate
```

No Linux ou macOS:

```bash
source .venv/bin/activate
```

Instale as dependências:

```bash
pip install -r requirements.txt
```

## Execução

Para reproduzir as métricas e figuras usando os dados do trabalho:

```bash
python -m codigo.executar_tudo
```

Os resultados serão criados nas pastas `dados/processados` e `figuras`.

Para também baixar e analisar caminhos da API RIPEstat:

```bash
python -m codigo.executar_tudo --com-ripe --data-hora 2026-07-16T16:00:00Z
```

A coleta pela RIPEstat exige acesso à Internet. Os dados fixos utilizados no artigo estão em `dados/referencia`.
