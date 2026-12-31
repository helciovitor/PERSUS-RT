# QC Base mestra e base limpa (Etapa 5)

**Script:** `src/s09_base_mestra.py`  
**Entradas:** `01_sia_ar/ar_apac.parquet` (coorte `201907–202610`), `macrorregioes_municipios.csv`, `municipios_geo.parquet`, `ceps_brasil_cep8/cep5.parquet`, `cnes_destino_geo.parquet`, `servicos_greenfield_elegiveis.csv`.  
**Saídas:** `mestra.parquet`, `limpa.parquet`, `qc_base.csv`, `excluidos_limpa.csv`, `maiores_distancias_mestra.csv`.

## Contagens

| Item | Valor |
|---|---:|
| Linhas da mestra (todas as APACs da coorte) | 1.132.463 |
| Linhas da base limpa | 1.129.599 |
| Excluídas da limpa | 2.864 |
| `flag_cep_discordante_ou_outlier` | 2.860 |
| `flag_cep_uf_divergente` | 664 |
| `flag_intra_mun_gt100km` | 1.654 |
| `flag_outlier_gt2500km` | 583 |
| `flag_mun_sem_match` (municípios ignorados `310000`/`350000`) | 4 |
| Pares únicos `(lat_orig, lon_orig, lat_dest, lon_dest)` para Haversine | 414.668 |
| `dist_haversine_km` nula | 0 |
| Códigos DF históricos normalizados (origem) | 33 |
| Códigos DF históricos normalizados (destino) | 0 |

- A união lógica dos três flags totaliza 2.860 linhas; as 4 linhas de município ignorado (`310000`, `1` linha; `350000`, `3` linhas) não têm vínculo territorial e foram excluídas adicionalmente da limpa, com flag própria. Assim, `limpa = mestra − flag_cep_discordante_ou_outlier − flag_mun_sem_match`.
- A coluna `AP_CNSPCN` não foi mantida na mestra (LGPD); não houve deduplicação por CNS.

## Distribuição geográfica da coorte (mestra)

| Fonte | N |
|---|---:|
| Origem `cep8` / `cep5` / `Sede municipal` | 1.055.668 / 71.350 / 5.445 |
| Destino `cep8` / `cep5` / `Sede municipal` | 1.033.490 / 72.013 / 26.960 |
| Destino por fonte do CEP: `CNES_ST_2611` | 755.442 |
| Destino por fonte do CEP: `v4_cep_radioterapia` | 347.117 |
| Destino por fonte do CEP: `SEDE_MUNICIPAL` | 26.960 |
| Destino por fonte do CEP: `CNES_ST_2212` / `2512` / `2112` | 1.739 / 740 / 465 |
| `flag_destino_persus` (qualquer dos 100 projetos) | 365.488 |
| `flag_destino_greenfield` (12 elegíveis) | 14.731 |
| Origem `flag_cep_nao_encontrado` / fallback sede | 5.445 |
| Destino `flag_cep_nao_encontrado` / fallback sede | 26.960 |
| Destino `flag_ficha_html` | 26.960 APACs (5 CNES) |

## Tipo de fluxo (mestra)

| Tipo de fluxo | N |
|---|---:|
| Intra-municipal | 450.166 |
| Intra-regional | 248.803 |
| Intra-macrorregional | 239.841 |
| Inter-macrorregional (mesma UF) | 167.239 |
| Interestadual | 26.410 |
| NULL (município de origem sem match) | 4 |

## Distância (Haversine, R = 6371,0088 km)

| Base | N | Média | Mediana | P25 | P75 | P90 | Máximo |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mestra | 1.132.463 | 71,57 | 21,04 | 7,23 | 74,32 | 183,01 | 3.788,72 |
| Limpa | 1.129.599 | 69,79 | 20,90 | 7,21 | 73,80 | 181,42 | 2.495,04 |

**Distância da limpa por tipo de fluxo:** Intra-municipal mediana 5,73 km / P90 15,5; Intra-regional 25,44 / 68,3; Intra-macrorregional 71,80 / 167,4; Inter-macrorregional 155,91 / 400,5; Interestadual 346,75 / 1.506,9.

**Observações:** `dist_haversine_km_corrigido = 1,3 × dist_haversine_km` é apenas coluna de registro, não usada nos testes. Foram excluídas da limpa 664 APACs com CEP de origem em UF divergente do município de residência (com base no CNEFE), 1.654 APACs intra-municipais com distância > 100 km e 583 APACs com distância > 2.500 km (sobreposições contadas uma vez na união). As maiores distâncias da mestra concentram-se em fluxos interestaduais de RR/AC para o Sudeste.
