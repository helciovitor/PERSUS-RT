# PER/SUS I e acesso geográfico à radioterapia no SUS

Projeto de pesquisa sobre o impacto do Plano de Expansão da Radioterapia no SUS (PER/SUS I) no acesso geográfico à radioterapia no Brasil, com coorte de APACs de radioterapia de `201907` a `202610`.

## Status

- **Gate A (plano):** aprovado em 31/12/2026.
- **Gate B (greenfield):** aprovado em 31/12/2026 — 12 serviços elegíveis.
- **Etapas 1–7:** executadas (ambiente, SIA-AR, greenfield, geocodificação, base mestra/limpa, estatística, entregáveis).
- Plano completo e registro de status: [`PLANO_EXECUCAO.md`](PLANO_EXECUCAO.md).

## Estrutura

```text
src/
  s01_baixar_sia_ar.py          download do histórico SIA-AR 201201-201906
  s02_converter_sia_ar.py       DBC -> Parquet por arquivo
  s03_consolidar_sia_ar.py      bronze + coorte + QC SIA-AR
  s04_selecionar_greenfield.py  seleção greenfield (Gate B)
  s05_cnefe_cep.py              CNEFE 2022 -> CEP8/CEP5 (27 UFs)
  s06_cnes_st.py                CNES/ST -> CEP dos destinos
  s07_municipios_geo.py         sedes municipais
  s08_cnes_destino_geo.py       cascata de CEP dos CNES de destino
  s09_base_mestra.py            mestra/limpa, fluxos, Haversine, flags
  s10_analises_estatisticas.py  análises finais e sensibilidades
  s11_entregaveis.py            figuras, manuscrito, painel HTML
  s12_manifesto.py              manifesto SHA-256 dos arquivos finais
data/raw/                       DBCs históricos, CNES/ST, CNEFE/CSV temporários, sedes (não versionar)
data/intermediate/              DuckDB e temporários (não versionar)
00_auditoria/                   listing FTP e hashes iniciais
01_sia_ar/                      Parquets e QC do SIA-AR
02_greenfield/                  seleção greenfield e auditoria (Gate B)
03_territorio_geo/              CNEFE, sedes, CNES/ST, ceps_brasil_latlon.parquet
04_base_geocodificada/          mestra.parquet, limpa.parquet, QC
05_estatistica/                 tabelas estatísticas e sensibilidades
06_entregaveis/                 figuras 300 dpi, manuscrito, painel HTML, manifesto
logs/                           logs de execução
```

## Ambiente

- Python 3.12 em `.venv/`; dependências em `requirements.txt`.
- Stack: `duckdb`, `pyarrow`, `pandas`, `numpy`, `scipy`, `statsmodels`, `matplotlib`, `plotly`, `requests`, `beautifulsoup4`, `lxml`, `pyreaddbc`, `dbfread`.
- A conversão DBC→DBF usa `pyreaddbc` e copia os DBCs para um caminho temporário ASCII (o caminho do projeto tem acento).

## Ordem de execução

1. `python src/s01_baixar_sia_ar.py`
2. `python src/s02_converter_sia_ar.py`
3. `python src/s03_consolidar_sia_ar.py`
4. `python src/s04_selecionar_greenfield.py`
5. `python src/s05_cnefe_cep.py` (retomável por UF; SP em modo `--uf SP --chunked`)
6. `python src/s06_cnes_st.py`
7. `python src/s07_municipios_geo.py`
8. `python src/s08_cnes_destino_geo.py`
9. `python src/s09_base_mestra.py`
10. `python src/s10_analises_estatisticas.py` (somente após Gate B aprovado)
11. `python src/s11_entregaveis.py`
12. `python src/s12_manifesto.py`

## Principais resultados

- **SIA-AR:** 4.355 arquivos `AR*.dbc` convertidos; 3.202.740 linhas no bronze (`201110–202610`); 1.132.463 APACs na coorte `201907–202610`; 0 duplicatas pela chave `AP_AUTORIZ + AP_CODUNI + AP_CMP`; sem deduplicação por CNS.
- **Cobertura:** 26 UFs com estabelecimento na coorte. RR sem nenhum arquivo `AR` no FTP do DataSUS; AP a partir de `202512`; AC a partir de `202106`; SE a partir de `202005`; TO sem `201908`. Não existem `202611`/`202612`.
- **Greenfield:** 12 serviços elegíveis de 41 C/CB em operação, todos com zero APAC prévia no CNES, `n_pre_12m = 0` e `n_pre_24_13 = 0`, sem sobreposição temporal de janelas.
- **CNEFE:** 27 UFs, 931.499 CEP8 e 24.649 CEP5, 111.101.824 endereços válidos.
- **Base:** mestra 1.132.463 linhas; limpa 1.129.599 (excluídas 2.860 por `flag_cep_discordante_ou_outlier` e 4 por município ignorado); 414.668 pares únicos de Haversine.
- **Estatística:** 12 serviços × níveis macro/região × coortes limpa/intermunicipal; distância (Mann-Whitney, bootstrap 2.000, DiD OLS HC3/log1p/linear, clusters), fluxos, volume (Poisson com offset populacional), tempo diagnóstico→RT, event study mensal e sensibilidades (`-24..-13`, clusters, sobreposição, intermunicipais).

## Gate B — arquivos de auditoria

- `02_greenfield/servicos_greenfield_elegiveis.csv`
- `02_greenfield/log_projetos_excluidos_greenfield.csv`
- `02_greenfield/todos_projetos_auditados.csv`
- `02_greenfield/auditoria_greenfield.md`

## Entregáveis finais

- `06_entregaveis/manuscrito.md`
- `06_entregaveis/painel_interativo.html` (offline; abrir no navegador)
- `06_entregaveis/figuras/painel_<ID>.png` (12 painéis 2×2, 300 dpi) e `forest_plot_did_log1p.png`
- `06_entregaveis/perfis_estruturais.csv`, `series_mensais_servico.csv`
- `05_estatistica/*.csv` (tabelas por desfecho, fluxo, ano, região geográfica, UF, macrorregião, volume, absorção, event study e sensibilidades)
- `06_entregaveis/manifesto_arquivos.csv` (tamanhos e SHA-256)

## Reprodutibilidade e privacidade

- Semente fixa `20261231`; bootstrap de medianas com 2.000 réplicas por estatística de ordem.
- `AP_CNSPCN` não é mantido na base mestra (LGPD); dados brutos, Parquets, DuckDB e `.venv` não são versionados (ver `.gitignore`).
- O ambiente não possui Git instalado; a árvore está pronta para `git init`/publicação no GitHub.
