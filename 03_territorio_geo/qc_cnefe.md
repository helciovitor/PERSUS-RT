# QC CNEFE 2022 → CEP8/CEP5 (Etapa 4)

**Fonte:** `https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/CSV/UF/`  
**Processamento:** 27 UFs, uma por vez (`src/s05_cnefe_cep.py`); cada ZIP foi extraído, processado e apagado imediatamente (ZIPs e CSVs temporários removidos).  
**Filtros:** `CEP` numérico de 8 dígitos com zero à esquerda e ≠ `00000000`; latitude em `[-34, +6]`; longitude em `[-74, -28]`.  
**Agregação:** por `cep8` e por `cep5`; mediana de latitude, mediana de longitude, `n_enderecos`, `uf_cnefe` (moda) e `n_ufs`.  
**Consolidação:** em duplicata interestadual, mantido o registro com maior `n_enderecos` (6 CEP8 e 5 CEP5 descartados; ver `ceps_duplicados_interestaduais.csv`).

## Resultados

| Item | Valor |
|---|---:|
| UFs processadas | 27 |
| Endereços válidos (soma `n_enderecos` CEP8) | 111.101.824 |
| CEP8 únicos | 931.499 |
| CEP5 únicos | 24.649 |
| Duplicatas interestaduais CEP8 descartadas | 6 |
| Duplicatas interestaduais CEP5 descartadas | 5 |
| Latitude (CEP8) mín–máx | -33,689 a +4,669 |
| Longitude (CEP8) mín–máx | -72,926 a -32,413 |

**Produtos:** `ceps_brasil_latlon.parquet` (formato longo: `nivel`, `cep`, `lat_mediana`, `lon_mediana`, `n_enderecos`, `uf_cnefe`, `n_ufs`), `ceps_brasil_cep8.parquet`, `ceps_brasil_cep5.parquet`, `qc_cnefe.csv`.

**Observações:** SP (maior UF) foi processada em 10 buckets por prefixo do CEP8 para reduzir o pico de memória; o resultado é agregado por CEP dentro de cada bucket e consolidado. `n_enderecos` do CEP5 é a soma dos endereços com aquele prefixo5 (mediana calculada diretamente sobre os endereços, não pela média das medianas dos CEP8).
