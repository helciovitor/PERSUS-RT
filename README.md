# PER/SUS I e acesso geográfico à radioterapia no SUS

Projeto de pesquisa sobre o impacto do Plano de Expansão da Radioterapia no SUS (PER/SUS I) no acesso geográfico à radioterapia no Brasil, com coorte de APACs de radioterapia de `201907` a `202610`.

## Status

- **Gate A (plano):** aprovado em 31/12/2026.
- **Gate B (greenfield):** aprovado em 31/12/2026 — 12 serviços elegíveis.
- **Etapas 1–8:** executadas (ambiente, SIA-AR, greenfield, geocodificação, base mestra/limpa, estatística, entregáveis e artigo em PDF).
- Plano completo e registro de status: [`PLANO_EXECUCAO.md`](PLANO_EXECUCAO.md).
- **Artigo para submissão:** [`06_entregaveis/artigo_per_sus_rt.pdf`](06_entregaveis/artigo_per_sus_rt.pdf).

## Decisões metodológicas vigentes

- **Janela:** todas as comparações usam pré `t0-12..t0-1` e pós `t0+1..t0+12`, com `t0` excluído. A antiga sensibilidade `-24..-13` foi retirada dos entregáveis e do script estatístico.
- **Grupos de oferta prévia:** os 12 serviços são separados em **com RT prévia na macrorregião** (9) e **sem RT prévia na macrorregião** (3: C24, C31 e C40), conforme exista estabelecimento com APAC de RT faturada na macrorregião na janela `t0-12..t0-1`, excluído o próprio serviço. A classificação é de oferta (localização do estabelecimento executante) e não usa endereço de residência.
- **Cobertura SIA-AR:** os arquivos são organizados pela UF do estabelecimento executante (faturamento), não pela residência. UFs sem produção local (RR em todo o período; AP até `202511`; AC até `202105`; SE até `202004`) não têm arquivo próprio, mas seus residentes são captados quando tratados em outros estados; as 27 UFs estão representadas na origem.
- **Série:** termina em `202610`, última competência publicada; `202611` e `202612` ainda não estavam disponíveis.
- **CNPJ/mantenedor:** registro administrativo interno; não foi critério de elegibilidade nem entra na análise.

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
  s11_entregaveis.py            figuras, manuscrito, painel HTML, grupos
  s12_manifesto.py              manifesto SHA-256 dos arquivos finais
  s13_analise_grupos_figuras.py resumo por grupo e figuras do artigo
  s14_artigo_pdf.py             artigo acadêmico em PDF
data/raw/                       DBCs históricos, CNES/ST, CNEFE/CSV temporários (não versionar)
data/intermediate/              DuckDB e temporários (não versionar)
00_auditoria/                   listing FTP e hashes iniciais
01_sia_ar/                      Parquets e QC do SIA-AR
02_greenfield/                  seleção greenfield e auditoria (Gate B)
03_territorio_geo/              CNEFE, sedes, CNES/ST, ceps_brasil_latlon.parquet
04_base_geocodificada/          mestra.parquet, limpa.parquet, QC
05_estatistica/                 tabelas estatísticas, grupos e sensibilidades
06_entregaveis/                 figuras 300 dpi, manuscrito, painel, artigo PDF, manifesto
logs/                           logs de execução
```

## Ambiente

- Python 3.12 em `.venv/`; dependências em `requirements.txt` (inclui `reportlab` e `pymupdf` para o artigo).
- Stack: `duckdb`, `pyarrow`, `pandas`, `numpy`, `scipy`, `statsmodels`, `matplotlib`, `plotly`, `requests`, `beautifulsoup4`, `lxml`, `pyreaddbc`, `dbfread`, `reportlab`.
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
12. `python src/s13_analise_grupos_figuras.py`
13. `python src/s14_artigo_pdf.py`
14. `python src/s12_manifesto.py`

## Principais resultados

- **SIA-AR:** 4.355 arquivos `AR*.dbc` convertidos; 3.202.740 linhas no bronze (`201110–202610`); 1.132.463 APACs na coorte `201907–202610`; 0 duplicatas pela chave `AP_AUTORIZ + AP_CODUNI + AP_CMP`; sem deduplicação por CNS; 27 UFs de residência e 26 UFs de execução.
- **Greenfield:** 12 serviços elegíveis de 41 C/CB em operação, todos com zero APAC prévia no CNES, `n_pre_12m = 0` e `n_pre_24_13 = 0`, sem sobreposição temporal de janelas.
- **CNEFE:** 27 UFs, 931.499 CEP8 e 24.649 CEP5, 111.101.824 endereços válidos.
- **Base:** mestra 1.132.463 linhas; limpa 1.129.599 (excluídas 2.860 por `flag_cep_discordante_ou_outlier` e 4 por município ignorado); 414.668 pares únicos de Haversine; distância mediana global de 20,9 km.
- **Distância (macrorregião, coorte limpa):** redução significativa em 9/12 serviços, aumento em 1 (C33), sem efeito em 2; mediana de −21,9%.
- **Volume (Poisson com offset populacional, macro):** aumento significativo em 7/12 serviços, nenhuma redução; razão mediana de 1,21.
- **Absorção direta (macro, 1º ano):** mediana de 22,6% (6,4%–87,4%).
- **Grupos por oferta prévia na macrorregião:** nos 3 serviços sem RT prévia na macro (C24, C31, C40), DiD mediano de −77,0%, razão mediana de volume de 5,72 e absorção de 86,8%; nos 9 serviços com RT prévia na macro, −21,5%, 1,12 e 18,4%.

## Entregáveis finais

- `06_entregaveis/artigo_per_sus_rt.pdf` — artigo acadêmico (11 páginas, 5 figuras, 4 tabelas, referências).
- `06_entregaveis/manuscrito.md`
- `06_entregaveis/painel_interativo.html` (offline; abrir no navegador)
- `06_entregaveis/figuras/painel_<ID>.png` (12 painéis 2×2, 300 dpi), `forest_plot_did_log1p.png` e figuras do artigo (`artigo_fig1` a `artigo_fig5`)
- `06_entregaveis/grupos_oferta_previa_rt.csv`, `tabela_servicos_grupos.csv`, `series_mensais_servico.csv`
- `05_estatistica/*.csv` (tabelas por desfecho, fluxo, ano, região geográfica, UF, macrorregião, volume, absorção, event study, sensibilidades e resumo por grupo)
- `06_entregaveis/manifesto_arquivos.csv` (tamanhos e SHA-256)

## Reprodutibilidade e privacidade

- Semente fixa `20261231`; bootstrap de medianas com 2.000 réplicas por estatística de ordem.
- `AP_CNSPCN` não é mantido na base mestra (LGPD); dados brutos, Parquets, DuckDB e `.venv` não são versionados (ver `.gitignore`).
- O ambiente não possui Git instalado; a árvore está pronta para `git init`/publicação no GitHub.
