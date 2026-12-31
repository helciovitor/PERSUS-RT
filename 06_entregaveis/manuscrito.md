# Impacto do PER/SUS I no acesso geográfico à radioterapia no SUS: análise quasi-experimental de serviços greenfield (2019–2026)

## Resumo

Analisamos 1.129.599 APACs de radioterapia aprovadas no SUS entre julho de 2019 e outubro de 2026 (27 UFs previstas; 26 com dados de estabelecimento disponíveis). Selecionamos 12 serviços greenfield do PER/SUS I com zero APAC prévia no próprio CNES, janela completa de 12 meses antes e 12 meses depois do primeiro bloco de produção recorrente (t=0) e coerência territorial. No nível de macrorregião de saúde, o DiD em log1p(km) indicou redução estatisticamente significativa da distância em 9 de 12 serviços e aumento em 1; no nível de região de saúde, os resultados foram semelhantes em direção. O volume de APACs de residentes da área tratada cresceu, e a absorção direta pelo novo serviço foi substancial já no primeiro ano. Os resultados devem ser lidos à luz da ausência de dados do SIA-AR para Roraima e da cobertura parcial de Amapá, Acre e Sergipe no início da série.

## 1. Introdução

O acesso à radioterapia no SUS é marcado por desigualdades regionais de oferta, longas distâncias de deslocamento e vazios assistenciais. O Plano de Expansão da Radioterapia no SUS (PER/SUS I), instituído pela Portaria GM/MS nº 3.283/2017 no âmbito da Política Nacional de Atenção Oncológica, financiou a implantação e a ampliação de serviços de radioterapia em regiões prioritárias. Este estudo avalia se a entrada em operação de serviços greenfield (construção nova, sem acelerador linear prévio) modificou a distância percorrida, o deslocamento intermunicipal, o tempo diagnóstico→tratamento e o volume de atendimentos dos residentes das áreas assistidas.

## 2. Metodologia

### 2.1 Dados e coorte
- **SIA-AR/DataSUS:** APACs de radioterapia aprovadas, competências 201907–202610, todos os CID-10. Cada linha APAC foi mantida como unidade de análise; **não houve deduplicação por CNS**. 
- **Cobertura:** 4.355 arquivos AR*.dbc (201201–202610) convertidos; 3.202.740 linhas no bronze histórico e 1.132.463 APACs na coorte. O arquivo AR é organizado por competência de processamento e pode conter APACs de competências anteriores; a coorte foi filtrada por AP_CMP. Roraima não tem arquivo AR no FTP do DataSUS em nenhuma competência; Amapá existe a partir de 202512, Acre a partir de 202106 e Sergipe a partir de 202005. Não existiam arquivos 202611/202612.
- **Território:** `macrorregioes_municipios.csv`; códigos históricos do DF (530xxx) foram normalizados para 530010. Municípios de origem ignorados (310000/350000, 4 APACs) foram sinalizados e excluídos da base limpa.
- **Geocodificação:** CNEFE 2022 (27 UFs) agregado por CEP8 e CEP5 (mediana de latitude/longitude, n_enderecos, UF predominante; 931.499 CEP8 e 24.649 CEP5; duplicatas interestaduais mantiveram maior n_enderecos). Origem: AP_CEPPCN → CEP8 → CEP5 → sede municipal. Destino: CEP físico de radioterapia do PER/SUS validado (v4) ou CEP do CNES/ST (snapshot 202611, anteriores para 4 CNES ausentes) → CEP8/CEP5 → ficha HTML (5 CNES) → sede municipal. 
- **Distância:** Haversine em pares únicos de coordenadas (R = 6371,0088 km); `dist_haversine_km_corrigido = 1,3 ×` apenas como registro.
- **Flags e base limpa:** `flag_cep_uf_divergente`, `flag_intra_mun_gt100km`, `flag_outlier_gt2500km`, união em `flag_cep_discordante_ou_outlier`; a base limpa exclui essa união e as 4 APACs com município sem match (total excluído: 2.864; limpa = 1.129.599).

### 2.2 Seleção greenfield
De 100 projetos da planilha v4, 41 eram C/CB em operação efetiva no SUS; após auditar APAC prévia no CNES principal e secundário (histórico 201201–201906 e 201907 até a véspera), produção recorrente (primeiro bloco com ≥2 meses consecutivos, ignorando meses isolados separados por lacuna >90 dias), janela 12+12 (t0 entre 202007 e 202510) e coerência territorial, restaram **12 serviços** — todos com zero APAC prévia no próprio CNES. 
A auditoria de CNPJ identificou raiz de CNPJ com produção prévia em outro CNES em C22, C33, C36 e C41, porém em estabelecimentos/endereços distintos e sem APAC prévia com o CNPJ completo do projeto no CNES; esses serviços foram mantidos com alerta documentado. 

### 2.3 Desenho estatístico
- Para cada serviço e nível (macrorregião ou região de saúde), comparação pré (t0-12..t0-1) vs pós (t0+1..t0+12), excluindo t=0. 
- **Tratados:** APACs de residentes da macrorregião (nível macro) ou da região de saúde (nível região) do serviço. **Comparador:** APACs de residentes de todas as demais macrorregiões (fora da macro do serviço). 
- **Distância e tempo:** medianas, IIQ, média, P90; Mann-Whitney U bilateral e rank-biserial; bootstrap de 2.000 réplicas para diferenças de medianas e DiD de medianas; DiD OLS com HC3 em log1p(km), km, dias e log1p(dias), com sensibilidade de erros clusterizados por município e região de origem. 
- **Fluxos:** deslocamento intermunicipal = 1[tipo_fluxo ≠ Intra-municipal]; proporções, diferença em pontos percentuais, OR com IC95%, qui-quadrado/Fisher e DiD OLS HC3. 
- **Volume:** contagem de APACs por área de origem em janelas de 12 meses; variação %, IRR pós/pré no tratado (teste z de Poisson) e DiD multiplicativo de Poisson por área×período com offset log(população IBGE 2022), HC3 e cluster por área. 
- **Tempo diagnóstico→RT:** AR_DTINTR − AR_DTIDEN; excluídos apenas deste indicador datas ausentes/inválidas/futuras, inversão ou >1.825 dias; não foi aplicada a Lei dos 60 dias. 
- **Event study:** OLS log1p(km) mensal com dummies de mês e interações tratado×mês (referência t=-1; t=0 fora), teste conjunto dos leads; Poisson área-mês para volume. Semente fixa: 20261231. 

## 3. Resultados

### 3.1 Perfil da coorte
A base limpa tem 1.129.599 APACs; mediana da distância de 20,9 km (IIQ 7,2–73,8), média 69,8 km, P90 181,4 km e máximo 2.495,0 km. 39,7% dos tratamentos foram intra-municipais e 60,3% intermunicipais. A mediana do tempo diagnóstico→RT foi 154,0 dias (P90 544,0) na base limpa. 

### 3.2 Serviços greenfield
| ID | Município/UF | CNES | Licença/inauguração | t=0 | n pós 12m |
|---|---|---|---|---:|---:|
| C21 | Braganca Paulista/SP | 2704900 | 2020-06-16 | 202203 | 273 |
| C22 | Brasilia (Taguatinga)/DF | 0010499 | 2020-08-18 | 202509 | 515 |
| C24 | Itajai/SC | 2522691 | 2020-10-30 | 202202 | 603 |
| C31 | Rondonopolis/MT | 2396866 | 2021-04-09 | 202505 | 425 |
| C33 | Santo Andre/SP | 2080273 | 2021-11-09 | 202404 | 826 |
| C35 | Mogi Guacu/SP | 2096498 | 2022-03-15 | 202310 | 309 |
| C36 | Tubarao/SC | 2491710 | 2022-03-17 | 202310 | 346 |
| C38 | Bage/RS | 2261987 | 2022-09-08 | 202308 | 243 |
| C40 | Joacaba/SC | 2560771 | 2023-05-23 | 202410 | 670 |
| C41 | Fortaleza/CE | 2611686 | 2023-10-19 | 202408 | 410 |
| C43 | Jacarei/SP | 2085194 | 2024-04-09 | 202507 | 261 |
| C45 | Marilia/SP | 2083116 | 2025-01-03 | 202505 | 244 |

### 3.3 Distância
| ID | Nível | Efeito DiD (%) | IC95% | p | n trat pré/pós |
|---|---|---:|---|---:|---|
| C21 | macro | -21,6 | -29,0 a -13,5 | <0,001 | 969/1169 |
| C22 | macro | -23,0 | -28,5 a -17,2 | <0,001 | 857/1169 |
| C24 | macro | -77,0 | -79,2 a -74,7 | <0,001 | 74/690 |
| C31 | macro | -90,1 | -92,0 a -87,8 | <0,001 | 132/547 |
| C33 | macro | 8,8 | 2,6 a 15,3 | 0,005 | 1139/1889 |
| C35 | macro | -3,0 | -8,0 a 2,4 | 0,269 | 3012/3680 |
| C36 | macro | -8,7 | -16,4 a -0,2 | 0,045 | 963/1344 |
| C38 | macro | -35,3 | -43,2 a -26,4 | <0,001 | 1142/1322 |
| C40 | macro | -58,4 | -64,4 a -51,4 | <0,001 | 125/764 |
| C41 | macro | 3,0 | -1,0 a 7,2 | 0,140 | 4730/5448 |
| C43 | macro | -21,5 | -26,8 a -15,9 | <0,001 | 2585/2730 |
| C45 | macro | -22,2 | -30,3 a -13,0 | <0,001 | 1526/1653 |
| C21 | regiao | -65,6 | -70,0 a -60,5 | <0,001 | 273/378 |
| C22 | regiao | -23,0 | -28,5 a -17,2 | <0,001 | 857/1169 |
| C24 | regiao | -77,0 | -79,2 a -74,7 | <0,001 | 74/690 |
| C31 | regiao | -90,1 | -92,0 a -87,8 | <0,001 | 132/547 |
| C33 | regiao | 8,8 | 2,6 a 15,3 | 0,005 | 1139/1889 |
| C35 | regiao | -86,9 | -89,3 a -83,9 | <0,001 | 81/302 |
| C36 | regiao | -76,5 | -80,1 a -72,2 | <0,001 | 59/396 |
| C38 | regiao | -94,3 | -95,5 a -92,9 | <0,001 | 186/256 |
| C40 | regiao | -90,5 | -92,4 a -88,2 | <0,001 | 23/290 |
| C41 | regiao | 3,0 | -1,0 a 7,2 | 0,140 | 4730/5448 |
| C43 | regiao | -19,5 | -26,6 a -11,6 | <0,001 | 936/1102 |
| C45 | regiao | -43,5 | -51,8 a -33,8 | <0,001 | 499/589 |

Na macrorregião, a mediana do efeito DiD em log1p(km) foi -21,9% (variação de -90,1% a 8,8%). Na região de saúde, a mediana foi -71,0%. Os resultados por serviço e os IC95% bootstrap/Mann-Whitney estão em `05_estatistica/pre_vs_pos.csv`. 

### 3.4 Fluxos intermunicipais e retenção local
| ID | Efeito DiD (p.p.) | IC95% | p | % intermunicipal trat pré→pós |
|---|---:|---|---:|---|
| C21 | -6,7 | -11,0 a -2,4 | 0,002 | 56,1 → 49,3 |
| C22 | 0,8 | -0,6 a 2,3 | 0,246 | 2,1 → 3,2 |
| C24 | -34,9 | -38,5 a -31,3 | <0,001 | 100,0 → 64,9 |
| C31 | -47,7 | -51,9 a -43,5 | <0,001 | 100,0 → 52,3 |
| C33 | 14,8 | 11,2 a 18,4 | <0,001 | 35,6 → 50,2 |
| C35 | -4,9 | -7,2 a -2,6 | <0,001 | 70,4 → 64,9 |
| C36 | -2,9 | -6,6 a 0,8 | 0,130 | 73,4 → 69,9 |
| C38 | -11,1 | -15,0 a -7,1 | <0,001 | 52,5 → 40,4 |
| C40 | -7,0 | -8,8 a -5,1 | <0,001 | 100,0 → 92,9 |
| C41 | 0,9 | -0,8 a 2,6 | 0,292 | 23,0 → 24,0 |
| C43 | -14,5 | -17,1 a -11,8 | <0,001 | 61,4 → 47,3 |
| C45 | -5,0 | -8,2 a -1,8 | 0,002 | 71,4 → 66,4 |

### 3.5 Volume e absorção direta
| ID | Nível | N pré | N pós | Variação % | IRR pós/pré tratado (IC95%) | IRR-DiD Poisson (IC95%) | p DiD |
|---|---|---:|---:|---:|---|---|---:|
| C21 | macro | 969 | 1169 | 20,6 | 1,206 (1,108–1,314) | 1,140 (1,019–1,276) | 0,022 |
| C21 | regiao | 273 | 378 | 38,5 | 1,385 (1,185–1,618) | 1,309 (1,198–1,429) | <0,001 |
| C22 | macro | 857 | 1169 | 36,4 | 1,364 (1,249–1,490) | 1,298 (1,156–1,458) | <0,001 |
| C22 | regiao | 857 | 1169 | 36,4 | 1,364 (1,249–1,490) | 1,298 (1,190–1,416) | <0,001 |
| C24 | macro | 74 | 690 | 832,4 | 9,324 (7,337–11,851) | 8,883 (7,942–9,936) | <0,001 |
| C24 | regiao | 74 | 690 | 832,4 | 9,324 (7,337–11,851) | 8,883 (8,137–9,699) | <0,001 |
| C31 | macro | 132 | 547 | 314,4 | 4,144 (3,427–5,011) | 3,897 (3,469–4,378) | <0,001 |
| C31 | regiao | 132 | 547 | 314,4 | 4,144 (3,427–5,011) | 3,897 (3,566–4,259) | <0,001 |
| C33 | macro | 1139 | 1889 | 65,8 | 1,658 (1,541–1,785) | 1,516 (1,341–1,714) | <0,001 |
| C33 | regiao | 1139 | 1889 | 65,8 | 1,658 (1,541–1,785) | 1,516 (1,378–1,668) | <0,001 |
| C35 | macro | 3012 | 3680 | 22,2 | 1,222 (1,164–1,282) | 1,123 (0,992–1,272) | 0,068 |
| C35 | regiao | 81 | 302 | 272,8 | 3,728 (2,918–4,765) | 3,427 (3,110–3,776) | <0,001 |
| C36 | macro | 963 | 1344 | 39,6 | 1,396 (1,285–1,516) | 1,282 (1,134–1,449) | <0,001 |
| C36 | regiao | 59 | 396 | 571,2 | 6,712 (5,106–8,823) | 6,165 (5,605–6,782) | <0,001 |
| C38 | macro | 1142 | 1322 | 15,8 | 1,158 (1,069–1,253) | 1,083 (0,957–1,225) | 0,207 |
| C38 | regiao | 186 | 256 | 37,6 | 1,376 (1,140–1,662) | 1,287 (1,170–1,417) | <0,001 |
| C40 | macro | 125 | 764 | 511,2 | 6,112 (5,059–7,384) | 5,720 (5,085–6,435) | <0,001 |
| C40 | regiao | 23 | 290 | 1.160,9 | 12,609 (8,247–19,278) | 11,800 (10,764–12,936) | <0,001 |
| C41 | macro | 4730 | 5448 | 15,2 | 1,152 (1,108–1,198) | 1,073 (0,953–1,209) | 0,244 |
| C41 | regiao | 4730 | 5448 | 15,2 | 1,152 (1,108–1,198) | 1,073 (0,979–1,176) | 0,130 |
| C43 | macro | 2585 | 2730 | 5,6 | 1,056 (1,001–1,114) | 0,992 (0,881–1,116) | 0,892 |
| C43 | regiao | 936 | 1102 | 17,7 | 1,177 (1,079–1,285) | 1,106 (1,011–1,209) | 0,028 |
| C45 | macro | 1526 | 1653 | 8,3 | 1,083 (1,010–1,161) | 1,017 (0,905–1,142) | 0,782 |
| C45 | regiao | 499 | 589 | 18,0 | 1,180 (1,048–1,330) | 1,108 (1,013–1,211) | 0,024 |

**Absorção direta (macrorregião):**
| ID | Absorção pós (%) | N no greenfield / N da área |
|---|---:|---|
| C21 | 19,4 | 227/1169 |
| C22 | 38,7 | 452/1169 |
| C24 | 87,4 | 603/690 |
| C31 | 77,7 | 425/547 |
| C33 | 31,9 | 603/1889 |
| C35 | 8,4 | 309/3680 |
| C36 | 25,7 | 346/1344 |
| C38 | 18,4 | 243/1322 |
| C40 | 86,8 | 663/764 |
| C41 | 6,4 | 351/5448 |
| C43 | 9,6 | 261/2730 |
| C45 | 14,7 | 243/1653 |

### 3.6 Tempo diagnóstico→RT e event study
| ID | Efeito DiD (dias) | IC95% | p |
|---|---:|---|---:|
| C21 | 23,0 | -2,5 a 48,5 | 0,077 |
| C22 | -128,9 | -152,5 a -105,3 | <0,001 |
| C24 | 43,5 | -17,5 a 104,5 | 0,162 |
| C31 | 26,4 | -35,7 a 88,6 | 0,404 |
| C33 | -7,7 | -30,5 a 15,2 | 0,510 |
| C35 | 26,1 | 12,1 a 40,0 | <0,001 |
| C36 | 32,6 | 7,9 a 57,3 | 0,010 |
| C38 | 7,8 | -14,2 a 29,7 | 0,487 |
| C40 | 53,1 | 20,8 a 85,5 | 0,001 |
| C41 | -10,6 | -21,5 a 0,2 | 0,054 |
| C43 | 10,8 | -4,0 a 25,6 | 0,151 |
| C45 | -19,6 | -41,5 a 2,2 | 0,078 |

O teste conjunto dos leads do event study de distância (t=-12..-2) não rejeitou tendências paralelas (p≥0,05) em 15 de 24 combinações serviço×nível; os coeficientes mensais estão em `05_estatistica/event_study_mensal.csv`. 

### 3.7 Sensibilidades
- **Janela -24..-13:** rodada para os 12 serviços (todos com n_pre_12m=0); no nível de área de origem produziu 120 estimativas válidas (n_pre do serviço segue NE/zero). 
- **Clusters:** 264 estimativas com erros clusterizados por município/região/área estão em `sensibilidade_clusters.csv`; a significância dos principais efeitos foi comparada com HC3. 
- **Sobreposição:** nenhum dos 12 serviços tem janela sobreposta na mesma macrorregião ou município (`sensibilidade_sobreposicoes.csv`). 
- **Coorte intermunicipal:** resultados replicados em `sensibilidade_intermunicipais.csv`; a proporção intermunicipal não é estimada nessa subcoorte por ser constante. 

## 4. Discussão por perfis estruturais

Os 12 serviços não são homogêneos. A classificação operacional abaixo combina a existência de outro destino de RT no município no pré-período (12 meses antes de t0) e o volume prévio de APACs de residentes da macrorregião; é descritiva e está em `06_entregaveis/perfis_estruturais.csv`.

| ID | Município/UF | Perfil | N pré macro | Destinos RT pré na macro | Outros destinos RT no município (pré) |
|---|---|---|---:|---:|---:|
| C21 | Braganca Paulista/SP | Preenchimento de vazios (n_pre do serviço = 0/1) | 969 | 15 | 0 |
| C22 | Brasilia (Taguatinga)/DF | Polo metropolitano já assistido | 857 | 5 | 2 |
| C24 | Itajai/SC | Deserto geográfico de alto impacto | 74 | 3 | 0 |
| C31 | Rondonopolis/MT | Deserto geográfico de alto impacto | 132 | 5 | 0 |
| C33 | Santo Andre/SP | Polo metropolitano já assistido | 1139 | 13 | 1 |
| C35 | Mogi Guacu/SP | Preenchimento de vazios (n_pre do serviço = 0/1) | 3012 | 24 | 0 |
| C36 | Tubarao/SC | Preenchimento de vazios (n_pre do serviço = 0/1) | 963 | 3 | 0 |
| C38 | Bage/RS | Preenchimento de vazios (n_pre do serviço = 0/1) | 1142 | 7 | 0 |
| C40 | Joacaba/SC | Deserto geográfico de alto impacto | 125 | 7 | 0 |
| C41 | Fortaleza/CE | Polo metropolitano já assistido | 4730 | 4 | 2 |
| C43 | Jacarei/SP | Preenchimento de vazios (n_pre do serviço = 0/1) | 2585 | 17 | 0 |
| C45 | Marilia/SP | Polo metropolitano já assistido | 1526 | 14 | 1 |

### 4.1 Desertos geográficos de alto impacto
Serviços implantados em áreas com grande base populacional e oferta prévia restrita de radioterapia tendem a apresentar os maiores efeitos sobre distância e absorção. Nesses casos, o novo serviço reduz a necessidade de deslocamentos longos e captura parcela relevante dos residentes da própria macrorregião já no primeiro ano. A interpretação deve considerar que a região de saúde pode ter números pequenos no pré, produzindo DiD de maior magnitude e maior incerteza.

### 4.2 Preenchimento de vazios com n_pre = 0/1
Todos os 12 serviços tinham n_pre_12m = 0 no próprio CNES, ou seja, são greenfield por construção. A produção pré-existente da área de origem em outros serviços funciona como contrafactual; onde ela é baixa, a sensibilidade -24..-13 e os testes de tendências paralelas são especialmente importantes. Nesses locais, o ganho de acesso pode ser mais bem medido pela absorção direta e pela redução do deslocamento intermunicipal do que apenas pelo volume total.

### 4.3 Polos metropolitanos já assistidos
Quatro serviços foram classificados como polos metropolitanos já assistidos (C22 Taguatinga/DF, C33 Santo André/SP, C41 Fortaleza/CE e C45 Marília/SP): o município já possuía outro destino de RT no pré-período. Nesses polos, o efeito sobre distância tende a ser menor ou mais localizado (reorganização de fluxos dentro da região metropolitana), enquanto a absorção e o volume podem crescer pela oferta adicional. A auditoria de CNPJ/endereço não encontrou APAC prévia no mesmo CNES, mas o alerta de raiz de CNPJ (C22, C33, C36, C41) deve ser explicitado nas limitações.

## 5. Limitações
- **Cobertura SIA-AR:** Roraima sem arquivo AR em todo o período; Amapá só a partir de 202512; Acre a partir de 202106; Sergipe a partir de 202005. O comparador nacional, portanto, não inclui RR e tem cobertura parcial dos demais no início da série.
- **Potência e pré-período:** todos os serviços têm n_pre=0; as estimativas de distância/tempo no pré vêm dos residentes da área atendidos em outros serviços, não do serviço greenfield. O DiD de volume usa áreas de origem e offset populacional, mas não controla oferta de outros serviços nem demanda reprimida.
- **Geocodificação:** CEP de origem é aproximado por CEP8/CEP5/sede; 5 CNES de destino usaram sede municipal; o CEP físico de RT do PER/SUS foi preservado quando validado. Não há coordenada do bunker/endereço exato para todos os CNES.
- **CNPJ/mantenedor:** C22, C33, C36 e C41 compartilham raiz de CNPJ com outros CNES; a auditoria considerou CNPJ completo e endereço, mas não substitui análise de rede.
- **Desenho:** DiD de áreas com tratamento escalonado e janelas próprias; serviços podem gerar transbordamento para macrorregiões vizinhas. Event study de distância limitado à coorte limpa; volume mensal é ruidoso.
- **Dados:** competência 202610 é preliminar (sem arquivos 202611/202612 no FTP); SIA não captura procedimentos não aprovados ou fora do SUS; APAC é unidade de tratamento, não de paciente.

## 6. Conclusões

O PER/SUS I ampliou a oferta de radioterapia em áreas selecionadas e, nos 12 serviços greenfield elegíveis, associou-se a redução da distância mediana de deslocamento e a aumento do volume de APACs de residentes das áreas tratadas, com absorção direta relevante no primeiro ano. Os efeitos são heterogêneos: mais intensos onde a oferta prévia era escassa e mais localizados em polos metropolitanos já assistidos. A expansão da cobertura do SIA-AR (especialmente RR) e o monitoramento contínuo das coortes pós-2026 são necessários para estimativas mais precisas.

## Referências
- Brasil. Ministério da Saúde. Portaria de Consolidação nº 5/2017, Cap. VI, Seção II (arts. 668–678).
- Brasil. Ministério da Saúde. Portaria GM/MS nº 3.283, de 21 de dezembro de 2017 (Plano de Expansão da Radioterapia no SUS).
- Brasil. Ministério da Saúde. Portaria GM/MS nº 263, de 22 de fevereiro de 2019.
- Departamento de Informática do SUS (DATASUS). SIA/SUS — Arquivos de APAC de radioterapia (AR).
- IBGE. Cadastro Nacional de Endereços para Fins Estatísticos (CNEFE), Censo Demográfico 2022; Estimativas populacionais IBGE 2022.
- Ministério da Saúde. Plano de Expansão da Radioterapia no SUS (PER/SUS I) — planilha de projetos v4 e relatórios de situação.
