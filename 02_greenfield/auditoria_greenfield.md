# Auditoria Greenfield — Gate B

**Data:** 31/12/2026  
**Base SIA-AR:** coorte `201907–202610` (1.132.463 linhas) + histórico `201201–201906` (3.202.740 linhas no bronze, incluindo competências anteriores transportadas pelos arquivos). O menor `AP_CMP` no bronze é `201110`.  
**Fonte de seleção:** `persus1_projetos_pesquisa_v4_macro.csv` + `ar_hist` (SIA-AR).  
**Arquivos:** `servicos_greenfield_elegiveis.csv`, `log_projetos_excluidos_greenfield.csv`, `todos_projetos_auditados.csv`, `funil_selecao.csv`.

## 1. Regra aplicada

1. Universo: 100 projetos.
2. Exigido `tipologia_codigo ∈ {C, CB}`, não `excluido_cg` e `em_operacao_efetiva_sus_dez2026` iniciando em “Sim”. `C49` (pendente) e `E1`/`E3` (em execução) saíram aqui.
3. Data de referência: `dt_licenca_operacao`; na ausência, `dt_inauguracao_inicio_atendimento` completa. Datas parciais ou vazias não foram imputadas.
4. **APAC prévia:** qualquer linha com `AP_CODUNI` igual ao CNES principal ou secundário/associado e `AP_CMP` anterior ao mês da data de referência. Contagem separada em `201201–201906` e `201907–mês anterior à referência`. Zero APAC prévia no CNES era obrigatório.
5. **Registro administrativo de CNPJ (não utilizado na seleção nem na análise):** verificado se o CNPJ completo do projeto aparece em APAC prévia de outro CNES e se a raiz do CNPJ (8 primeiros dígitos) aparece em APAC prévia de outro estabelecimento. Também foi verificada a variação de CNPJ dentro do próprio CNES ao longo do tempo. Ver seção 5.
6. **`t = 0`:** primeiro mês do primeiro bloco com ≥ 2 meses consecutivos ativos, considerando APACs a partir do mês de referência; blocos separados por lacuna > 90 dias entre competências (distância entre o primeiro dia dos meses). Meses isolados antes de lacuna > 90 dias não definem `t=0`.
7. **Janela 12+12:** `t=0` entre `202007` e `202510`; pré = `t0-12..t0-1`; pós = `t0+1..t0+12`; `t=0` fora das janelas.
8. **Coerência territorial:** 100% dos municípios dos elegíveis com match no mapa oficial.
9. **Duplo CNES:** CNES principal e secundário auditados; executor = CNES com produção no período pós-referência. Se ambos produzissem, ficaria `cnos_executor_indefinido`.

## 2. Funil

| Etapa | N |
|---|---:|
| Projetos na v4 | 100 |
| Tipologia A/CV/EO (não C/CB) | 52 |
| C/CB excluídos pelo CG | 4 |
| C/CB sem operação efetiva no SUS (`E1`, `E3`, `C49`) | 3 |
| C/CB em operação auditados | 41 |
| Excluídos por APAC prévia | 4 |
| Excluídos por ausência de produção recorrente | 17 |
| Excluídos por `t=0` fora da janela `12+12` | 8 |
| **Elegíveis** | **12** |

> `C68` (CACON existente) aparece em `APAC_previa` (33.635 APACs antes da referência) e também tem `t=0` fora da janela; a categoria principal do log é `APAC_previa`.

## 3. Serviços elegíveis (12)

| ID | Hospital (v4) | Município/UF | CNES executor | Licença/inauguração | `t=0` | Pré 12m | Pós 12m | `n_pre` | `n_pos` | Meses ref→t0 |
|---|---|---|---|---|---:|---|---|---:|---:|---:|
| C21 | Hospital Universitario Sao Francisco | Bragança Paulista/SP | 2704900 | 2020-06-16 | 202203 | 202103–202202 | 202204–202303 | 0 | 273 | 21 |
| C22 | Hospital Regional de Taguatinga - HRT | Brasília (Taguatinga)/DF | 0010499 | 2020-08-18 | 202509 | 202409–202508 | 202510–202609 | 0 | 515 | 61 |
| C24 | Hospital Marieta Konder | Itajaí/SC | 2522691 | 2020-10-30 | 202202 | 202102–202201 | 202203–202302 | 0 | 603 | 16 |
| C31 | Santa Casa de Misericordia e Maternidade de Rondonopolis | Rondonópolis/MT | 2396866 | 2021-04-09 | 202505 | 202405–202504 | 202506–202605 | 0 | 425 | 49 |
| C33 | Hospital Estadual Mario Covas | Santo André/SP | 2080273 | 2021-11-09 | 202404 | 202304–202403 | 202405–202504 | 0 | 826 | 29 |
| C35 | Hospital Municipal Dr. Tabajara Ramos | Mogi Guaçu/SP | 2096498 | 2022-03-15 | 202310 | 202210–202309 | 202311–202410 | 0 | 309 | 19 |
| C36 | Hospital Nossa Senhora da Conceicao | Tubarão/SC | 2491710 | 2022-03-17 | 202310 | 202210–202309 | 202311–202410 | 0 | 346 | 19 |
| C38 | Hospital da Santa Casa de Caridade de Bage | Bagé/RS | 2261987 | 2022-09-08 | 202308 | 202208–202307 | 202309–202408 | 0 | 243 | 11 |
| C40 | Hospital Universitario Santa Terezinha | Joaçaba/SC | 2560771 | 2023-05-23 | 202410 | 202310–202409 | 202411–202510 | 0 | 670 | 17 |
| C41 | Hospital Cura D'ars - Sociedade Beneficente Sao Camilo | Fortaleza/CE | 2611686 | 2023-10-19 | 202408 | 202308–202407 | 202409–202508 | 0 | 410 | 10 |
| C43 | Hospital Sao Francisco de Assis | Jacareí/SP | 2085194 | 2024-04-09 | 202507 | 202407–202506 | 202508–202607 | 0 | 261 | 15 |
| C45 | Santa Casa de Misericordia de Marilia | Marília/SP | 2083116 | 2025-01-03 | 202505 | 202405–202504 | 202506–202605 | 0 | 244 | 4 |

- Todos os 12 têm `confirmado_zero_apac_previa = Sim`, `prior_apac_total = 0` e `prior_apac_mesmo_cnpj_completo = 0`.
- Todos os 12 têm `n_pre_12m = 0` e `n_pre_24_13 = 0` (histórico de elegibilidade); todas as comparações do estudo usam a janela t0-12..t0-1 vs t0+1..t0+12.
- Não há sobreposição temporal entre janelas de elegíveis na mesma macrorregião ou no mesmo município.
- Nenhum elegível tem `flag_inversao_cronologica = Sim`.
- A lista completa, com as colunas extras de auditoria, está em `servicos_greenfield_elegiveis.csv`; o log dos 100 projetos está em `log_projetos_excluidos_greenfield.csv`.

## 4. Casos especiais auditados

- **C32 (HGRS/CICAN, Salvador/BA):** CNES principal `0003859` sem APAC; secundário `0003921` (CICAN) com 567 APACs, todas de `202512` em diante. Executor identificado como `0003921`; `t=0=202512`, fora da janela `12+12`. Excluído por `fora_janela_12+12`.
- **C65 (Teixeira de Freitas/BA):** CNES `2301318` e `4578732` sem nenhuma APAC no histórico; excluído por `sem_producao_recorrente`.
- **C44 (Rio de Janeiro/RJ):** `flag_inversao_cronologica=Sim`; zero APAC em `2269384`; excluído por `sem_producao_recorrente` (inversão não resolvida documentalmente, sem produção para contradizer a licença).
- **C69 (Pariquera-Açu/SP):** `flag_inversao_cronologica=Sim`; zero APAC em `2077434`; excluído por `sem_producao_recorrente`.
- **C68 (Campina Grande do Sul/PR):** serviço CACON existente; 33.635 APACs anteriores à inauguração/referência; excluído por `APAC_previa` (e `fora_janela_12+12`).
- **C28, C30, C47:** APAC prévia relevante (`15.822`, `11.354` e `4.773` linhas antes da referência, respectivamente); excluídos por `APAC_previa`.
- **C37, C39, C51, C52, C59, C62, C63:** primeiro bloco recorrente após `202510`; excluídos por `fora_janela_12+12`.
- **C49:** `em_operacao_efetiva_sus_dez2026` pendente; excluído por `sem_operacao_efetiva_sus`.
- **E1, E3:** em execução; excluídos por `sem_operacao_efetiva_sus`.
- **E2 (Boa Vista/RR):** sem APAC no CNES; excluído por `sem_producao_recorrente`. A UF não tem faturamento local próprio; residentes tratados em outros estados não configuram produção do serviço.

## 5. Nota administrativa sobre CNPJ (não utilizada na seleção nem na análise)

**Esta seção é apenas registro administrativo interno.** CNPJ, razão social ou vínculo de mantenedor não foram critérios de elegibilidade nem entram em qualquer análise. A elegibilidade foi definida exclusivamente pelo estabelecimento (CNES) e pela produção assistencial (zero APAC prévia no próprio CNES). As informações abaixo foram coletadas na auditoria do Gate B e ficam mantidas como nota, sem uso analítico.



| ID | CNPJ v4 | APAC prévia com mesmo CNPJ completo | Raiz do CNPJ com APAC prévia em outro CNES | CNES antigo(s) | Leitura da auditoria |
|---|---|---:|---|---|---|
| C22 | 00394700000965 | 0 | 3.545 | 0010456 | CNES 0010456 = Hospital de Base do DF (ficha atual: CNPJ 28481233000172, SMHS Q. 101, Asa Sul, Brasília). CNPJ/endereço diferentes do HRT (QNC, Taguatinga). Serviço novo no HRT, mas **já havia RT no mesmo município/DF** (já havia RT no município/DF no pré). |
| C33 | 46374500014497 | 0 | 38.682 | 6123740, 2790602, 2079720 | CNES antigos = Instituto do Câncer do Estado de São Paulo (São Paulo/SP), Hospital Estadual Bauru (Bauru/SP) e Hospital Guilherme Álvaro (Santos/SP), todos da Secretaria de Estado da Saúde de SP (mesma raiz 46374500, CNPJs filiais distintos). Estabelecimentos e endereços diferentes; produção antiga encerrada antes de 2024. |
| C41 | 60975737003509 | 0 | 16.684 | 3126838 | CNES 3126838 = Hospital Regional do Vale do Paraíba (Taubaté/SP), Sociedade Beneficente São Camilo (mesma raiz, filial distinta). Estabelecimento e endereço diferentes, outro estado. |
| C36 | 28700530007689 | 0 | 12.582 | 2558246 | No próprio CNES 2491710, as APACs de `202310–202606` usam CNPJ `60922168005307` (1.166 linhas) e as de `202607–202610` usam o CNPJ da v4 `28700530007689` (179 linhas). A raiz `60922168` tem 12.582 APACs prévias em outro CNES, 2558246 (Blumenau/SC), entre `201507` e `202202`. Não há APAC antes de `202310` no CNES 2491710. Produção contínua; registro administrativo, sem efeito na elegibilidade. |

- **Nenhum** dos 12 elegíveis tem APAC prévia com o CNPJ completo do projeto. A auditoria de raiz considerou tanto o CNPJ da v4 quanto as raízes de CNPJ efetivamente presentes nas APACs do próprio CNES.
- Nos casos C22, C33, C36 e C41 o vínculo de CNPJ é administrativo e não foi utilizado na seleção nem na análise; os 12 permanecem elegíveis.
- O C22 tem `dt_inauguracao_inicio_atendimento = 2020-09-30`, porém a primeira APAC no CNES é `202509` (61 meses após a licença). O `t=0` foi definido pela produção real, conforme regra aprovada; a defasagem deve ser discutida como limitação e não como prova de funcionamento anterior.

## 6. Limitações desta etapa

- A contagem de APAC prévia usa o mês de competência (`AP_CMP < mês da referência`); APACs no próprio mês da licença são tratados como pós-referência. Essa escolha é conservadora para não classificar como “prévia” uma APAC do mês de início.
- Os arquivos `AR` são organizados pela UF do estabelecimento executante, e não pela residência. A ausência de arquivo próprio para RR em todo o período, para AP antes de `202512`, AC antes de `202106` e parte de SE reflete essa organização do faturamento: residentes dessas UFs tratados em outros estados são captados normalmente. Não há imputação.
- A ficha HTML foi consultada apenas para os CNES antigos com mesma raiz de CNPJ de C22, C33 e C41; não houve varredura completa de endereços de todos os estabelecimentos. Para C36, o CNES antigo 2558246 foi identificado pelo SIA-AR (Blumenau/SC), mas a ficha HTML não foi consultada nesta etapa.
- `C22` (Taguatinga/DF), `C33` (Santo André/SP), `C36` (Tubarão/SC) e `C41` (Fortaleza/CE) foram mantidos por não terem APAC prévia **no próprio CNES** e por cumprirem todos os critérios aprovados. A classificação adotada nas etapas seguintes é por oferta prévia de RT na macrorregião (com vs. sem), definida pela localização do estabelecimento executante.
