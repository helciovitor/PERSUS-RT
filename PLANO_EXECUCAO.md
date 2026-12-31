# Plano de Execução — PER/SUS I e Acesso Geográfico à Radioterapia no SUS

**Projeto:** `C:\Users\user\Desktop\Dr Hélcio\PersusRT`  
**Competência analítica:** `201907` a `202610` (88 meses)  
**Status geral:** **ETAPAS 0–8 CONCLUÍDAS — GATES A E B APROVADOS**  
**Última atualização:** 31/12/2026  
**Modo:** Implementação (Gate A e Gate B aprovados; estatísticas finais executadas após o Gate B)

> **Nota de revisão (31/12/2026):** após o Gate B, todas as comparações passaram a usar apenas a janela `-12..-1` (a sensibilidade `-24..-13` foi retirada do script estatístico e dos entregáveis); a cobertura SIA-AR foi reinterpretada como organização do faturamento pela UF de execução (27 UFs de residência, 26 de execução; sem imputação); `202610` é a última competência publicada e `202611/202612` ainda não estavam disponíveis; CNPJ/mantenedor ficou apenas como nota administrativa interna. A classificação dos serviços passou a ser binária por oferta prévia de RT na macrorregião (com vs. sem), gerada por `src/s13_analise_grupos_figuras.py`, e o artigo em PDF por `src/s14_artigo_pdf.py`.

---

## 1. Contexto científico e decisões já aprovadas

- **Objeto:** impacto do Plano de Expansão da Radioterapia no SUS (PER/SUS I) no acesso geográfico à radioterapia no Brasil.
- **Base legal:** Portaria de Consolidação nº 5/2017 (Cap. VI, Seção II, arts. 668–678) e Portaria GM/MS nº 3.283/2017.
- **Recorte principal:** competências `201907` a `202610`, incluindo todas as 27 UFs. O marco inicial reflete a transição para cobrança por procedimento único de radioterapia (pós-Portaria nº 263/2019).
- **Escopo clínico:** **todos os CID-10**. Qualquer menção a “câncer de mama” em roteiro antigo deve ser ignorada.
- **Unidade primária:** **cada linha APAC de radioterapia aprovada (tratamento único)**. **Não deduplicar por `AP_CNSPCN` (CNS)**. CNS será usado apenas para auditoria e não integrará os entregáveis analíticos.
- **Histórico pré-2019:** baixar `AR*.dbc` de `201201–201906` **exclusivamente** para auditar produção prévia nos CNES candidatos a *greenfield* e permitir a sensibilidade `-24..-13`; a coorte analítica permanece `201907–202610`.
- **Greenfield:** apenas tipologias `C`/`CB` sem acelerador linear prévio, com zero APAC prévia no CNES (principal e secundário/associado), produção recorrente após licenciamento/inauguração, janela completa `12+12` e coerência territorial 100%.
- **Tempo `t=0`:** primeira competência/início consistente pós-licenciamento. APACs isoladas/espúrias com lacuna `> 90 dias` são desconsideradas **somente** na detecção de `t=0`, nunca para excluir linhas da coorte analítica.
- **Baixa produção prévia:** não descartar `n_pre = 0` ou `< 5`; registrar `NE` na janela estrita `-12..-1` e rodar sensibilidade automática `-24..-13`.
- **Arquitetura:** Python + DuckDB + Parquet; scripts numerados e retomáveis em `src/`; dados brutos em `data/raw/`; produtos por etapa em pastas na raiz; CSV apenas em entregáveis finais.
- **Checkpoint obrigatório:** **Gate B** após a seleção *greenfield* (`servicos_greenfield_elegiveis.csv` + `log_projetos_excluidos_greenfield.csv`). **Nenhum teste estatístico final será rodado antes da aprovação nesse gate.**
- **Relatórios PDF do MS:** não bloqueiam a execução se a planilha v4 estiver presente.

---

## 2. Auditoria local já realizada (Etapa 0 — concluída em leitura)

### 2.1 Arquivos presentes na raiz

| Arquivo | Tamanho | SHA-256 | Situação |
|---|---:|---|---|
| `macrorregioes_municipios.csv` | 514.335 bytes | `9E73AE2E...6097DE17` | **OK** |
| `persus1_projetos_pesquisa_v4_macro.csv` | 88.865 bytes | `A5F1D554...75CA945` | **OK** |
| `Situacao dos Projetos  PB e PE NOVEMBRO_2026 (1).pdf` | 4.072.017 bytes | `8D1AC649...31CFA86D` | Presente; não lido/validado; aparenta cobrir apenas PB/PE e não substitui o relatório completo |
| `.\\dbc\\` | 3.464 arquivos / 617.406.587 bytes | — | **Parcialmente incompleto** (ver 2.4) |

Não existem ainda: `src/`, `data/`, `logs/`, `.gitignore`, `PLANO_EXECUCAO.md` na raiz.

### 2.2 `macrorregioes_municipios.csv`

- **5.571 linhas**, **5.571 municípios únicos**, **27 UFs**, códigos IBGE com 6 dígitos, sem duplicatas e sem células vazias.
- `530010` (Brasília/DF) presente com **1 linha**; `510183` (Boa Esperança do Norte/MT) presente.
- Colunas: `Regiao do Pais`, `UF`, `Codigo Macrorregiao Interestadual de Saude`, `Macrorregiao Interestadual de Saude`, `Codigo Macrorregiao de Saude`, `Macrorregiao de Saude`, `Codigo Regiao de Saude`, `Regiao de Saude`, `Codigo Municipio`, `Municipio`, `Populacao Estimada IBGE 2022`.
- **Regra:** usar sempre os **códigos** (`cod_municipio`, `cod_regiao_saude`, `cod_macrorregiao_saude`), nunca apenas nomes (há homônimos entre UFs). A coluna `UF` usa nomes por extenso sem acento; o código IBGE do município é a chave de UF.

### 2.3 `persus1_projetos_pesquisa_v4_macro.csv`

- **100 projetos**, 100 `id_projeto_persus` únicos; todos os CNES com 7 dígitos e todos os `ibge_mun6` com 6 dígitos.
- **100% de match** de `ibge_mun6` com o mapa municipal; **0 divergências** de UF, código de região de saúde ou código de macrorregião quando comparados pelos códigos. Há 1 divergência de nome: `C22` usa “Brasilia (Taguatinga)” e o mapa usa “Brasilia”; **não é erro de código**.
- Todos os CEPs de radioterapia têm formato válido com 8 dígitos (com hífen).
- Tipologias: `A=32`, `C=40`, `CB=8`, `CV=11`, `EO=9`.
- `eh_construcao_ou_criacao_c_cb = Sim`: 48 projetos. `candidato_greenfield` com “Sim”: 36; “Parcial”: 4; “Não”: 60.
- `excluido_cg`: 8 projetos (4 `A` e 4 `C`).
- `C/CB` não excluídos pelo CG: **44**. Destes:
  - **41** com `em_operacao_efetiva_sus_dez2026` iniciando em “Sim”;
  - **2** em execução (`E1`, `E3`);
  - **1** pendente sem atendimento até convênio estadual (`C49`).
- Dos 41 em operação: **40** após retirar `C68` (explicitamente “Serviço já existente — CACON”); **26** têm data de licença/inauguração até `31/10/2025` e são os únicos que ainda podem completar `12+12` dentro de `201907–202610`. **O número final de elegíveis será ≤ 26** e só será fechado no Gate B.
- **Datas:** `dt_inauguracao_inicio_atendimento` vazia em 93/100; `dt_licenca_operacao` vazia em 11/100. Entre os 41 em operação, 40 têm licença e 4 têm inauguração (3 têm ambas).
- **`flag_inversao_cronologica = Sim` em 3 projetos:** `C18` (`A`, não é greenfield), `C44` (`C`, licença `2024-11-07`, sem inauguração) e `C69` (`C`, licença `2026-07-13`, sem inauguração). `C69` já falha pela janela; `C44` exigirá auditoria específica.
- **Casos de duplo CNES:** `C32` (`0003859` / `0003921`; observação da v4 indica que o AL PER/SUS estaria no CICAN `0003921`, endereço/CEP distinto do HGRS `0003859`) e `C65` (`2301318` / `4578732`). Ambos serão auditados.
- **Outros casos relevantes:** `C22` (novo serviço em UF com RT prévia; inaugurado em 30/09/2020), `C28` (confirmar se serviço próprio pré-2021), `C29` (novo serviço em município com RT prévia), `C49` (sem atendimento até nov/2026), `C68` (CACON existente, sem licença, inauguração em 12/06/2026), `C51` (consta em operação, mas verificar produção), `E2` (Boa Vista/RR, iniciado em 15/10/2026; fora da janela e RR sem dados).
- **Campos `cnes_secundario_ou_associado`:** apenas 2 preenchidos (`C32`, `C65`).
- **Projetos que compartilham CNES com outros projetos não-C/CB:** `C16`/`AD7` (CNES `2077477`, A/EO) e `AD14`/`EX1` (CNES `2273462`, EO/A); não são candidatos greenfield, mas entram na checagem de múltiplos projetos no mesmo estabelecimento.

### 2.4 Acervo `dbc/` — principais achados

- **3.464 arquivos**: 2.314 `AR*.dbc` (APAC de radioterapia), 1.140 `AR*.dbf` (conversões parciais), 6 `PA*.dbc` (outro grupo SIA, **não usar**), 1 `.bat`, 1 `.py`, 1 `.txt`.
- **`AR*.dbc`:** 2.314 arquivos, competências `201901` a `202610` (94 meses). No recorte `201907–202610` (88 meses), existem **2.170 arquivos AR**.
- **Cobertura no recorte por UF:**
  - **18 UFs com 88/88 meses:** AL, BA, CE, ES, GO, MA, MG, MS, PB, PE, PI, PR, RJ, RN, RO, RS, SC, SP.
  - **5 UFs com 87/88:** AM (falta `202201`), DF (`201908`), MT (`202402`), PA (`202203`), TO (`201908`).
  - **AC:** 65/88 (faltam `201907–202105`).
  - **AP:** 11/88 (presente apenas `202512–202610`; faltam `201907–202511`).
  - **SE:** 75/88 (faltam `201907–202007`).
  - **RR:** **0/88** (nenhum arquivo `ARRR*`).
- **Nenhuma competência tem as 27 UFs.** Em `202610` há **26 UFs** (falta RR). Portanto, a exigência de integridade das 27 UFs **não está atendida pelo acervo local**.
- **Histórico pré-2019:** ausente. Os arquivos locais começam em `201901`, portanto faltam `201201–201812` para a auditoria histórica e para a sensibilidade `-24..-13` (que, para `t=0` mínimo em `202007`, precisa de `201807–201906`).
- **`AR*.dbf`:** 52 competências (`202206–202609`), 635.414 linhas na amostra convertida. **0 duplicatas exatas** e **0 duplicatas** na chave `AP_AUTORIZ + AP_CODUNI + AP_CMP`. Isso é uma amostra parcial; a auditoria será repetida sobre todos os DBC convertidos.
- **Achado metodológico crítico:** o mês do arquivo **não é** a competência. Exemplos:
  - `ARBA2501.dbf`: 808 linhas; 723 com `AP_CMP=202501`, 78 com `202412`, 4 com `202411`, 3 com `202410` (85 linhas fora do mês do arquivo).
  - `ARSP2401.dbf`: 2.817 linhas; 2.436 com `AP_CMP=202401` e 381 com competências anteriores.
  - `ARBA2412.dbf`: 654 linhas; 106 com competências anteriores.
- **Consequência:** a coorte deve ser filtrada por **`AP_CMP`** (não pelo nome do arquivo). Para fechar `202610`, podem existir APACs com `AP_CMP=202610` reportadas nos arquivos de processos `202611` e `202612`; o acervo atual termina em `202610`. Será necessário verificar o FTP e baixar esses arquivos de cauda, se disponíveis.
- **Duplicidade:** a chave `AP_AUTORIZ + AP_CODUNI + AP_CMP` foi única nos 52 meses convertidos; ainda assim, a Etapa 2 fará auditoria de duplicatas exatas em toda a base. Não haverá deduplicação por CNS.
- **Arquivos `PA*.dbc`:** 6 arquivos de `201905–201906`; não pertencem à base AR e serão ignorados.

### 2.5 Ambiente e infraestrutura

- **Python:** 3.12.10, 3.14 e 3.15 disponíveis. **Nenhum** dos ambientes possui `pandas`, `duckdb`, `pyarrow`, `pysus`, `pyreaddbc`, `dbfread`, `numpy`, `scipy`, `statsmodels`, `matplotlib`, `geopandas`, `shapely`, `requests`, `bs4`, `lxml`, `fitz`, `pypdf` ou `pdfplumber`.
- **R:** não instalado. **Git:** não instalado.
- **Disco:** ~275 GB livres. **RAM:** 7,8 GB total, ~0,8 GB livres no momento da auditoria. O passo CNEFE (uma UF por vez) exigirá processamento streaming/por blocos e, idealmente, fechar aplicativos pesados.
- **Pacote de conversão existente:** `dbc/EXECUTAR_NO_WINDOWS.bat` e `dbc/unir_dbc_sia.py` (PySUS, Python 3.14) presentes; não foram executados.

---

## 3. Bloqueios e decisões que precisam de aprovação

### Gate A — autorização inicial (obrigatório antes de qualquer download/instalação)

1. Autorizar a criação de `.venv` e instalação do stack Python listado na Etapa 1.
2. Autorizar downloads do FTP DataSUS/IBGE/GitHub:
   - `AR*.dbc` faltantes de `201907–202610` (incluindo RR, AP, AC, SE e lacunas pontuais);
   - `AR*.dbc` históricos `201201–201906`;
   - cauda `202611`/`202612`, se existir, para fechar `AP_CMP=202610` (decisão recomendada);
   - CNES/ST e fichas HTML apenas para auditoria;
   - CNEFE 2022 (27 UFs, uma por vez, apagando o ZIP após o resumo);
   - CSV de sedes municipais e fallback para `510183`.
3. Autorizar a criação de pastas, `.gitignore`, `src/` e a cópia deste plano para a raiz.

> **Sem “aprovado” explícito, nenhuma dessas ações será executada.**

### Decisões metodológicas propostas (podem ser aprovadas em bloco)

| # | Tema | Proposta |
|---|---|---|
| D1 | Fechamento de `202610` | Incluir arquivos de processo `202611` e `202612` (se publicados) apenas para capturar APACs com `AP_CMP=202610`; se não existirem, registrar que o mês é preliminar. |
| D2 | Zero APAC prévia | Considerar “prévia” toda APAC no CNES principal/secundário **antes da data de referência** (`dt_licenca_operacao`; se ausente, `dt_inauguracao`), pesquisando `201201` até a véspera. APACs após a licença não são “prévias”; as isoladas após licença são apenas ignoradas para achar `t=0`. |
| D3 | Produção recorrente / `t=0` | `t=0` = primeiro mês do primeiro bloco com **≥ 2 meses consecutivos** com pelo menos 1 APAC, após a data de referência; blocos separados por lacuna `> 90 dias` entre competências. Meses isolados antes de lacuna `> 90 dias` não definem `t=0`. |
| D4 | Unidade de análise do DiD | Para cada serviço greenfield `g` na macro `M_g` (ou região `R_g`): **tratados** = linhas com `cod_macro_origem = M_g` (no nível macro) ou `cod_regiao_origem = R_g` (no nível região); **comparador nacional** = linhas com `cod_macro_origem ≠ M_g`. Em nível regional, o controle também exclui toda a macro `M_g`. |
| D5 | Volume | Contar APACs por área de origem (região/macro) em janelas de 12 meses; Poisson com offset `log(população IBGE 2022)`; IRR pós/pré no tratado e DiD multiplicativo de Poisson com interação `tratado × pós`; erro clusterizado por área. |
| D6 | Absorção direta | Fração das APACs de residentes da macro/região avaliada que foram realizadas no serviço greenfield, pré vs pós; reportar também a variação em p.p. |
| D7 | Retenção local | Operacionalizada como `tipo_fluxo = Intra-municipal`; deslocamento intermunicipal é o complemento (`tipo_fluxo ≠ Intra-municipal`). |
| D8 | CNES/ST | Usar snapshot mais recente disponível (`202610` ou último publicado); para CNES não encontrados, buscar snapshots anteriores (`201907`, `202212`); ficha HTML apenas para ausentes/divergentes; nunca sobrescrever o CEP físico de RT dos projetos PER/SUS. |

---

## 4. Organização de pastas e scripts

```text
PersusRT/
├─ PLANO_EXECUCAO.md                  # este plano (após Gate A)
├─ README.md
├─ requirements.txt
├─ .gitignore
├─ src/                               # scripts numerados e retomáveis
│  ├─ s00_auditoria.py
│  ├─ s01_setup_repo.py
│  ├─ s02_baixar_sia_ar.py
│  ├─ s03_converter_apac_ar.py
│  ├─ s04_selecionar_greenfield.py
│  ├─ s05_cnefe_cep.py
│  ├─ s06_cnes_st.py
│  ├─ s07_base_mestra.py
│  ├─ s08_analises_estatisticas.py
│  ├─ s09_graficos.py
│  ├─ s10_relatorio_painel.py
│  └─ common.py
├─ data/
│  ├─ raw/                            # DBC, CNES, CNEFE ZIPs, sedes (não versionar)
│  ├─ intermediate/                   # Parquets de trabalho
│  └─ outputs/                        # CSV finais, figuras, manuscrito, HTML
├─ dbc/                               # acervo bruto já existente (não versionar)
├─ logs/                              # logs de execução e auditoria
├─ 00_auditoria/                      # inventário, hashes, QC inicial
├─ 01_sia_ar/                         # Parquet APAC-AR + QC SIA
├─ 02_greenfield/                     # CSVs e auditoria greenfield (GATE B)
├─ 03_territorio_geo/                 # CNEFE, sedes, CNES/ST, ceps_brasil_latlon.parquet
├─ 04_base_geocodificada/             # mestra.parquet, limpa.parquet, QC
├─ 05_estatistica/                    # tabelas CSV, event study, sensibilidades
└─ 06_entregaveis/                    # figuras 300 dpi, manuscrito, painel HTML
```

**`.gitignore` mínimo:** `.venv/`, `__pycache__/`, `*.pyc`, `dbc/`, `data/raw/`, `*.dbc`, `*.dbf`, `*.zip`, `logs/*.log`, `*.parquet` intermediários/pesados, `*.tmp`. Os entregáveis finais leves (CSV, PNG, MD, HTML) podem ser versionados; os Parquets grandes ficam fora do Git ou em release/LFS.

---

## 5. Etapas, produtos e critérios de aceite

### Etapa 0 — Auditoria local (CONCLUÍDA)

**Feito:** inventário, hashes, contagem e cobertura dos DBC/DBF, integridade dos dois CSVs, auditoria de datas/CNES/duplicatas da planilha v4, checagem do ambiente. **Nada foi baixado, instalado ou alterado.**

**Achados bloqueantes:** cobertura SIA incompleta; histórico pré-2019 ausente; stack Python ausente. **Nenhum arquivo obrigatório da raiz está faltando.**

---

### Gate A — Aprovação do plano e autorização de execução

**Aguardando o usuário.** Ao aprovar, executar a Etapa 1 e seguir uma etapa por vez, reportando ao final de cada uma.

---

### Etapa 1 — Setup do repositório e ambiente

**Objetivo:** preparar o terreno sem tocar nos dados.

**Ações:**
1. Criar `.venv` com Python 3.12 (preferencial) e instalar, com versões registradas em `requirements.txt`:
   - `duckdb`, `pyarrow`, `pandas`, `numpy`, `scipy`, `statsmodels`, `matplotlib`, `requests`, `beautifulsoup4`, `lxml`, `plotly`, `pysus` (para DBC; se incompatível no 3.12, criar `.venv314` só para conversão e documentar).
2. Criar a árvore de diretórios acima, `logs/`, `.gitignore`, `README.md` e `src/common.py` (paths, logging, hash, conexão DuckDB, semente aleatória fixa).
3. Copiar este plano para `PLANO_EXECUCAO.md` na raiz e iniciar o histórico de status.
4. Opcional: `git init` local (sem remoto), somente se autorizado; não é pré-requisito para as análises.

**Produtos:** `.venv/`, `requirements.txt`, `src/common.py`, diretórios, plano na raiz, log de setup.

**Aceite:** imports de fumaça OK (`duckdb`, `pandas`, `scipy`, `statsmodels`, `pysus`); nenhum dado baixado ainda; plano na raiz idêntico ao aprovado.

---

### Etapa 2 — Aquisição e consolidação do SIA-SUS / APAC-AR

**Objetivo:** obter a coorte completa e confiável de APACs de radioterapia `201907–202610` e o histórico `201201–201906`.

**Ações:**
1. **Download SIA-AR** do diretório oficial `ftp://ftp.datasus.gov.br/dissemin/publicos/SIASUS/200801_/Dados/`:
   - baixar as lacunas do recorte: todas as competências de RR; `AP` de `201907–202511`; `AC` de `201907–202105`; `SE` de `201907–202007`; lacunas pontuais AM `202201`, DF `201908`, MT `202402`, PA `202203`, TO `201908`;
   - baixar histórico `201201–201906` (84 meses × 27 UFs; reaproveitar `201901–201906` já existentes);
   - verificar e baixar `202611` e `202612` para capturar `AP_CMP=202610` (D1), sem usá-los para incluir competências fora do recorte;
   - registrar URL, tamanho, data/hora e SHA-256 de cada arquivo; retentar falhas; nunca sobrescrever arquivo válido.
2. **Auditar o acervo final:** 27 UFs × 88 competências (ou justificativa formal para ausência); integridade de tamanho/magic; consistência de schema entre anos.
3. **Converter DBC → Parquet bruto** (bronze) com todas as 74 colunas, via PySUS/DuckDB/PyArrow:
   - manter `arquivo_origem`, `linha_origem`, `uf_arquivo`, `competencia_arquivo`;
   - particionar por `AP_CMP` (ano/mês) e UF do estabelecimento (`AP_UFMUN`);
   - preservar `AP_CNSPCN` apenas no bronze restrito; não usar para deduplicar.
4. **Harmonizar schema:** tipos, datas `YYYYMMDD`, códigos com zero à esquerda, campos ausentes em anos antigos, `AP_CMP` como `YYYYMM`.
5. **QC obrigatório:**
   - contagem de linhas por `AP_CMP × UF`; checar 27 UFs em todos os 88 meses;
   - faixa de `AP_CMP`; quantas linhas em cada arquivo têm competência anterior ao mês do arquivo;
   - duplicatas exatas (todas as colunas) e por `AP_AUTORIZ + AP_CODUNI + AP_CMP` dentro e entre arquivos; registrar e **não** remover duplicatas por CNS;
   - `AP_CODUNI` com 7 dígitos; `AP_UFMUN`/`AP_MUNPCN` com 6 dígitos; CIDs não vazios;
   - datas inválidas; `AR_DTINTR - AR_DTIDEN`; `AP_CEPPCN`; volumes mensais;
   - comparar contagens com os DBF já convertidos onde houver sobreposição.
6. **Critério de parada:** se faltar UF/competência obrigatória após o download, **não seguir** para a Etapa 3 sem decisão explícita do usuário; registrar no QC.

**Produtos:** `01_sia_ar/ar_apac_bronze.parquet` (ou dataset particionado), `01_sia_ar/ar_apac.parquet` (campos analíticos), `01_sia_ar/qc_sia_ar.csv`, `01_sia_ar/qc_sia_ar.md`, `01_sia_ar/duplicatas_auditoria.csv`.

**Aceite:** 27 UFs nas 88 competências; 0 duplicatas exatas não explicadas; checagem de `AP_CMP`×arquivo documentada; schemas harmonizados; relatório QC revisado.

---

### Etapa 3 — Seleção dos serviços *greenfield*, `t=0` e auditoria prévia (GATE B)

**Objetivo:** produzir a lista de serviços elegíveis e o log de exclusões, com trilha de auditoria reproduzível, **antes de qualquer teste estatístico final**.

**Ações:**
1. **Universo inicial:** 100 projetos da v4. Filtrar `tipologia_codigo ∈ {C, CB}`; remover `excluido_cg`; remover os que não estão em operação efetiva (`E1`, `E3`) e registrar. `C49` (pendente) e `C68` (CACON existente) entram na auditoria e serão excluídos pelo critério que falharem (produção recorrente e APAC prévia, respectivamente). **Não** usar `candidato_greenfield` como filtro automático: os “Parciais” serão decididos pela auditoria.
2. **Universo CNES:** para cada projeto, montar conjunto de CNES = principal + `cnes_secundario_ou_associado`. Normalizar 7 dígitos. Para `C32` e `C65`, auditar os dois CNES quanto a APAC e definir o executor; se não houver evidência suficiente, excluir com motivo `cnos_executor_indefinido`.
3. **Auditoria de APAC prévia (histórico):**
   - buscar APACs com `AP_CODUNI` em qualquer CNES candidato em `201201–201906` e em `201907` até a véspera de `dt_licenca_ou_inauguracao`;
   - para suspeita de CNES reaproveitado/migrado, cruzar CNPJ e CEP/endereço do estabelecimento (campos disponíveis no SIA e na v4), documentando;
   - **qualquer APAC prévia** antes da data de referência ⇒ excluir com `motivo = APAC_previa` (data e contagem no log), salvo erro documental comprovado que corrija a data de referência; nesse caso registrar a correção e a fonte.
   - `confirmado_zero_apac_previa = True` somente se ambos os CNES estiverem limpos no período auditado.
4. **Data de referência:** `dt_licenca_operacao` (ANSN/CNEN); se ausente, `dt_inauguracao_inicio_atendimento`; se ambas ausentes, `data_referencia_ausente` e usar o primeiro bloco recorrente com flag. Datas parciais (ex.: “2021” em `C28`) não serão inventadas: usar a licença completa.
5. **Detecção de `t=0` (D3):**
   - considerar APACs no CNES candidato com competência `≥ 201907` e `≥` mês da data de referência;
   - contar APACs por competência; ordernar meses ativos;
   - agrupar em blocos em que meses consecutivos ativos distam `≤ 90 dias` entre si; lacuna `> 90 dias` abre novo bloco;
   - `t=0` = primeiro mês do primeiro bloco com **≥ 2 meses consecutivos ativos**;
   - meses ativos isolados antes de lacuna `> 90 dias` são ignorados **apenas** para definir `t=0` e listados em `observacoes_auditoria`; suas linhas permanecem na coorte analítica;
   - `data_virada_primeira_apac` = data da primeira linha APAC do bloco qualificado (`AP_DTINIC` ou `AR_DTINTR`; se ambas inválidas, primeiro dia de `comp_zero_t0`);
   - se não houver bloco recorrente ⇒ excluir `sem_producao_recorrente`.
6. **Janela `12+12`:** manter somente `t=0` entre `202007` e `202510`; pré = `t0-12 .. t0-1`; pós = `t0+1 .. t0+12`; `t=0` fora das janelas. Fora desse intervalo ⇒ excluir `fora_janela_12+12`.
7. **`n_pre` e sensibilidade:** contar APACs no CNES em `-12..-1` (`n_pre_12m`) e em `-24..-13` (`n_pre_24_13`). Não descartar por `n_pre < 5`; marcar `n_pre_12m_ne = True` (NE) quando `< 5` e disparar automaticamente a sensibilidade `-24..-13`.
8. **Coerência territorial:** exigir match 100% de município, região e macrorregião de saúde para o município do serviço (códigos); caso contrário excluir `territorio_sem_match`.
9. **Checagens de integridade e sobreposição:**
   - `flag_inversao_cronologica = Sim` (C44, C69, C18): auditar contra APAC/histórico e fontes; se a inversão não for resolvida, excluir `inversao_cronologica_nao_resolvida`;
   - múltiplos projetos no mesmo CNES ou mesmo estabelecimento: listar, definir projeto representante e evitar dupla contagem;
   - sobreposição temporal de janelas de serviços elegíveis na mesma macrorregião ou município: gerar `flag_sobreposicao_macro`, `flag_sobreposicao_municipio`, `ids_sobrepostos`;
   - serviços com `n_pre=0/1` e “desertos” serão mantidos e marcados.
10. **Produtos obrigatórios do Gate B:**
    - `02_greenfield/servicos_greenfield_elegiveis.csv` com, no mínimo: `id_projeto_persus`, `hospital`, `municipio`, `uf`, `cnes`, `cnes_secundario`, `dt_licenca_ou_inauguracao`, `data_virada_primeira_apac`, `comp_zero_t0`, `periodo_pre_12m`, `periodo_pos_12m`, `confirmado_zero_apac_previa`, `cod_regiao_saude`, `cod_macrorregiao_saude`, `observacoes_auditoria`; adicionar `n_pre_12m`, `n_pre_24_13`, `n_pre_12m_ne`, `n_pos_12m`, `flag_inversao_cronologica`, flags de sobreposição e fonte da data.
    - `02_greenfield/log_projetos_excluidos_greenfield.csv` com todos os projetos não elegíveis (idealmente os 100, com `elegivel=False` e motivo), contendo `id_projeto_persus`, `tipologia_codigo`, `cnes`, `municipio`, `uf`, `motivo_categoria`, `motivo_detalhe`, `evidencia`, `data_auditoria`.
    - `02_greenfield/auditoria_greenfield.md` com funil de seleção, contagens por motivo, casos C32/C65/C44/C69/C68/C49, sobreposições e lista final.
    - `02_greenfield/sobreposicoes_greenfield.csv`.
11. **GATE B — parada obrigatória.** Apresentar os arquivos e o funil ao usuário. **Não rodar nenhuma regressão/teste estatístico final** até aprovação explícita. A Etapa 4 (geocodificação) só começa depois do Gate B, salvo autorização expressa para adiantá-la sem testes.

**Aceite:** todos os 100 projetos classificados; elegíveis com `t=0` e janelas verificados; zero APAC prévia comprovado ou exclusão registrada; logs auditáveis; aprovação do usuário no Gate B.

---

### Etapa 4 — Geocodificação territorial, CNEFE e CNES/ST

**Objetivo:** construir o lookup de CEP→lat/lon e o cadastro geocodificado de destinos.

**Ações:**
1. **CNEFE 2022 (IBGE):**
   - baixar **1 UF por vez** de `https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/CSV/UF/`;
   - processar em streaming/blocos apenas `CEP`, `LATITUDE`, `LONGITUDE`; usar DuckDB com `memory_limit` e `temp_directory` (RAM livre baixa);
   - filtrar CEP numérico válido (`> 0`, 8 dígitos com zero à esquerda) e coordenadas válidas no Brasil (`-34 ≤ lat ≤ +6`, `-74 ≤ lon ≤ -28`);
   - calcular, por `cep8` e por `cep5`: mediana de latitude, mediana de longitude, `n_enderecos` e `uf_cnefe` (UF modal/da mediana; guardar `n_ufs`);
   - apagar ZIP e CSV extraído imediatamente após o resumo da UF;
   - consolidar as 27 UFs; em duplicatas interestaduais, manter o registro com maior `n_enderecos`; registrar descartes.
2. **`ceps_brasil_latlon.parquet`:** tabela longa com `nivel` (`cep8`/`cep5`), `cep`, `lat_mediana`, `lon_mediana`, `n_enderecos`, `uf_cnefe`; gerar também views/arquivos de lookup por nível. Este é o entregável oficial.
3. **Sedes municipais:** baixar `municipios.csv` (kelvins) e montar `municipios_geo.parquet` com `cod_municipio`, `uf`, `lat`, `lon`, `fonte`. Para `510183` e eventuais ausentes, usar fallback documentado (malha/sede oficial do IBGE; se indisponível, centroide da malha municipal via GeoJSON do IBGE), registrando fonte e método. Não usar sede de município vizinho.
4. **CNES/ST e destinos:**
   - identificar a lista única de `AP_CODUNI` (CNES) de destino na coorte SIA;
   - para não-PER/SUS, obter CEP via CNES/ST: começar pelo snapshot mais recente; para CNES ausente, buscar snapshots `201907` e `202212`; registrar `fonte_cep = CNES_ST_AAAAMM`;
   - se CEP inválido/ausente ou CEP não geocodificável no CNEFE, consultar a ficha HTML `Exibe_Ficha_Estabelecimento.asp?VCo_Unidade=<IBGE6><CNES7>` **apenas para auditoria/divergência**; registrar `FICHA_HTML`;
   - se ainda ausente, usar sede municipal do destino (`FALLBACK_SEDE`), com flag;
   - **PER/SUS:** prioridade 1 = `cep_radioterapia` físico da v4, validado; não sobrescrever cegamente com CEP da sede administrativa; para `C32`/`C65`, mapear ambos os CNES ao CEP de RT do executor definido no Gate B; para múltiplos projetos no mesmo CNES, manter o CEP de RT e registrar conflitos;
   - validar CEP contra CNEFE (existência, UF, município); divergência de UF → flag; CEP de RT que não geocodifica → cascata CNES/ST → ficha → sede, com `observacoes`.
5. **Produtos:** `03_territorio_geo/ceps_brasil_latlon.parquet`, `municipios_geo.parquet`, `cnes_destino_geo.parquet` (CNES→CEP→lat/lon→fonte), `qc_cnefe.csv`, `qc_cnes.md`, `ceps_duplicados_interestaduais.csv`.

**Aceite:** 27 UFs CNEFE processadas; `ceps_brasil_latlon.parquet` sem CEPs inválidos; 5.571 municípios com coordenadas (ou fallback documentado); 100% dos CNES de destino da coorte com CEP e coordenadas ou flag explícita; CEP de RT dos PER/SUS preservado quando validado.

> **Pausa sugerida:** conferir o QC de geocodificação antes da Etapa 5.

---

### Etapa 5 — Base mestra, base limpa e validação geográfica

**Objetivo:** unir SIA-AR, território, geocodificação, flags e distâncias, preservando a base mestra intacta.

**Ações:**
1. **Coorte analítica:** `AP_CMP` entre `201907` e `202610`; todas as UFs; todos os CID-10; **uma linha por APAC**; sem dedup por CNS; se houver duplicata exata, remover somente com log e aprovação.
2. **Vínculos territoriais:**
   - origem: `AP_MUNPCN` (município de residência) → `cod_regiao_origem`, `cod_macro_origem`, `uf_origem`;
   - destino: `AP_UFMUN` (município do estabelecimento) → `cod_regiao_destino`, `cod_macro_destino`, `uf_destino`;
   - normalizar códigos históricos do DF (`530040`, `530140`, `530170` etc. → `530010`) na origem e no destino; registrar quantos registros foram normalizados.
   - `flag_mun_sem_match`; se houver qualquer município sem match, listar e tratar antes de prosseguir.
3. **Geocodificação em cascata:**
   - origem: `AP_CEPPCN` → `cep8` (`CEP_exato`) → `cep5` (`CEP_prefixo5`) → `Sede_municipal`; guardar `fonte_geo_origem`, `cep_origem_usado`, `lat_origem`, `lon_origem`;
   - destino: CEP de RT validado (PER/SUS) ou CEP CNES/ST/ficha → `cep8`/`cep5` → `Sede_municipal`; guardar `fonte_geo_destino` etc.;
   - normalizar CEP: remover não-dígitos; completar 7 dígitos com zero à esquerda; 8 dígitos; não usar CEP inválido.
4. **Fluxos (`tipo_fluxo`), por códigos:**
   - `Intra-municipal`: `origem_mun == destino_mun`;
   - `Intra-regional`: mesma `cod_regiao_saude`;
   - `Intra-macrorregional`: mesma `cod_macrorregiao_saude`;
   - `Inter-macrorregional (mesma UF)`: mesma UF, macro diferente;
   - `Interestadual`: UF diferente.
5. **Vínculos PER/SUS:**
   - `flag_destino_persus = True` se `AP_CODUNI` ∈ CNES principal/secundário de qualquer um dos 100 projetos;
   - `flag_destino_greenfield = True` se ∈ CNES dos elegíveis do Gate B;
   - manter também `id_projeto_destino` quando houver match.
6. **Haversine:** calcular apenas em **pares únicos** `(lat_orig, lon_orig, lat_dest, lon_dest)`; `R = 6371.0088 km`; `dist_haversine_km`; `dist_haversine_km_corrigido = 1.3 × dist` apenas como coluna de registro, **não usada** em fórmulas/testes.
7. **Flags booleanas:**
   - `flag_cep_uf_divergente` (CEP encontrado no CNEFE cuja `uf_cnefe` difere da UF do município de origem/destino);
   - `flag_intra_mun_gt100km` (`tipo_fluxo == Intra-municipal` e distância > 100 km);
   - `flag_outlier_gt2500km` (distância > 2.500 km);
   - `flag_cep_discordante_ou_outlier = OR` das anteriores;
   - extras: `flag_cep_nao_encontrado`, `flag_fallback_sede`, `flag_destino_rt_cep_nao_validado`, `flag_mun_sem_match`.
8. **Bases:**
   - `04_base_geocodificada/mestra.parquet`: todas as linhas, com flags; **não filtrar**.
   - `04_base_geocodificada/limpa.parquet`: excluir somente `flag_cep_discordante_ou_outlier == True`.
   - Em análises exclusivamente intermunicipais, filtrar adicionalmente `tipo_fluxo != "Intra-municipal"` diretamente na `limpa`.
9. **QC:** contagens por fonte de geocodificação, tipo de fluxo, UF, flag; % de fallback; maiores distâncias; CEPs discordantes; sobreposição de CNES; checagem de `AP_CMP`; distribuição de `n` por serviço. `04_base_geocodificada/qc_base.md` e `qc_base.csv`.

**Aceite:** `mestra` e `limpa` com contagens reconciliadas; 100% dos registros com `tipo_fluxo` classificável (ou flag); flags calculadas; nenhuma linha removida da mestra por flag; `limpa` reproduzível por filtro.

> **Gate C (recomendado):** revisão rápida do QC da base antes dos testes finais. Se o usuário preferir, pode ser dispensado; o Gate B continua obrigatório.

---

### Etapa 6 — Análises estatísticas

**Pré-requisito:** Gate B aprovado (e, se aplicável, Gate C). Rodar em `05_estatistica/`, com semente fixa (`20261231`), scripts retomáveis e logs.

#### 6.1 Definições comuns

Para cada serviço greenfield `g`, com município `m_g`, região `r_g`, macrorregião `M_g` e `t0_g`:

- **Janelas:** `pré = t0-12..t0-1`; `pós = t0+1..t0+12`; `t=0` excluído das estimações (mas exibido nas séries/figuras).
- **Nível macro:** tratados = APACs com `cod_macro_origem = M_g`; comparador = `cod_macro_origem ≠ M_g` (nacional fora da macro).
- **Nível região:** tratados = `cod_regiao_origem = r_g`; comparador = `cod_macro_origem ≠ M_g` (nacional fora de toda a macro, para evitar contaminação).
- Em cada nível, rodar a coorte `limpa` e a subcoorte `intermunicipais` (`tipo_fluxo != Intra-municipal`).
- Em todas as tabelas: `n`, mediana, IIQ, média, P90 (para km e tempo), proporções e IC95% conforme o desfecho; registrar `n_pre`, `n_pos`, `n_controle_pre`, `n_controle_pos`.

#### 6.2 Desfecho 1 — Distância (km)

- Descritivos por grupo/janela e Brasil (comparador).
- **Mann-Whitney U** bilateral + **rank-biserial** (com direção e IC/bootstrap).
- **Bootstrap 2.000 réplicas** (semente fixa) para IC95% da diferença de medianas: (a) pré vs pós no tratado; (b) pós tratado vs pós comparador; (c) DiD de medianas `(pós−pré)_tratado − (pós−pré)_comparador`. Implementação vetorizada/em blocos; registrar tempo e tamanho amostral.
- **DiD OLS:**
  - `log1p(dist_haversine_km) ~ tratado * pos` com HC3; reportar β da interação, `(exp(β)-1)×100%` e IC95% transformado;
  - versão linear em km com HC3;
  - **sensibilidade com erros clusterizados** por `cod_municipio_origem` e por `cod_regiao_origem` (além do HC3).
- **Event study mensal** (`t = -12..+12`, `t=0` fora da regressão): interação `tratado × mês_evento`, com `t=-1` como referência; testar conjuntamente os leads (`t≤-2`) para tendências paralelas; reportar coeficientes e IC; para volume, Poisson com offset de população. Quando o número de meses/observações não permitir, reportar “NE”.

#### 6.3 Desfecho 2 — Deslocamento intermunicipal e retenção local

- `deslocamento_intermunicipal = 1[tipo_fluxo ≠ Intra-municipal]`; `retencao_local = 1[tipo_fluxo = Intra-municipal]` (D7).
- Proporções por grupo/janela; diferença em **pontos percentuais**; **OR** com IC95%; **qui-quadrado** (ou **Fisher exato** quando alguma célula esperada < 5).
- **DiD OLS HC3** (modelo de probabilidade linear) com interação `tratado × pos`; erros clusterizados por município/região como sensibilidade. Reportar em p.p.

#### 6.4 Desfecho 3 — Volume (n em 12 meses)

- Contar APACs por área de origem (macro/região) em cada janela.
- **Variação %** pós vs pré no tratado: `(n_pos - n_pre)/n_pre × 100`; se `n_pre=0`, reportar **NE** (não infinito).
- **Poisson IRR + teste z** para pós vs pré no tratado (contagem; offset de população quando comparando áreas).
- **DiD multiplicativo de Poisson:** `n ~ tratado * pos` com `offset(log(populacao_ibge_2022))`; o exponencial da interação é o IRR-DiD; IC95% e teste z; erros clusterizados por área de origem. No nível região, áreas = regiões de saúde; no macro, macrorregiões. População agregada dos municípios da área.
- **Absorção direta (D6):** por serviço, `APACs de residentes da área avaliada realizados no serviço greenfield / total de APACs de residentes da área` em cada janela; reportar pré, pós, diferença em p.p. e n. Para serviços com `n_pre=0`, pré = 0 e pós = valor observado (sem teste de razão).

#### 6.5 Desfecho 4 — Tempo diagnóstico → RT

- `dias = AR_DTINTR − AR_DTIDEN` (em dias corridos).
- **Excluir apenas deste indicador:** datas ausentes, inválidas, futuras, `AR_DTIDEN > AR_DTINTR`, `dias < 0` ou `dias > 1825` (5 anos). **Nunca aplicar a Lei dos 60 dias** nem traçar linha de 60 dias.
- Descritivos, Mann-Whitney U, rank-biserial, bootstrap 2.000, DiD OLS HC3 em dias e em `log1p(dias)`, com cluster por município/região como sensibilidade; `event study` análogo ao item 6.2.

#### 6.6 Sensibilidades obrigatórias

1. Janela `-24..-13` para serviços com `n_pre < 5` (e, por transparência, para todos os elegíveis como sensibilidade global).
2. Erros clusterizados por município e por região, além do HC3.
3. Exclusão de sobreposições (serviços com janelas sobrepostas na mesma macro/município, conforme flags do Gate B).
4. Coorte `limpa` vs `intermunicipais`.
5. Event study / tendências paralelas.
6. Registro de todos os `NE` (sem produção prévia, células pequenas, dados ausentes).

#### 6.7 Produtos estatísticos (CSV em `05_estatistica/`)

- `resumo_geral.csv` (completa, limpa, intermunicipais).
- `resumo_por_tipo_fluxo.csv`, `resumo_por_ano.csv`, `resumo_por_regiao_geografica.csv`, `resumo_por_uf.csv`, `resumo_por_macrorregiao.csv`.
- `pre_vs_pos.csv` (por serviço e consolidado; distância, tempo, proporções, volume).
- `did_resultados.csv` (log1p km, km linear, tempo dias/log1p, proporções, Poisson; HC3 e clusters; IC95%).
- `event_study_mensal.csv` (coeficientes por `t=-12..+12`, por serviço e pooled/consolidado; incluir `t=0` apenas como marcador descritivo).
- `absorcao_direta.csv`.
- `sensibilidade_janela_24_13.csv`, `sensibilidade_clusters.csv`, `sensibilidade_sobreposicoes.csv`, `sensibilidade_intermunicipais.csv`.
- `qc_estatistico.md` com tamanhos amostrais, `NE`, diagnósticos de paralelismo e decisões.

**Aceite:** todos os desfechos e níveis (região/macro) com resultados; HC3 e cluster; bootstrap com semente registrada; `NE` documentados; nenhuma regra não aprovada (ex.: Lei dos 60 dias, dedup por CNS, filtro de CID) aplicada.

---

### Etapa 7 — Gráficos, manuscrito e painel HTML

**Ações:**
1. **Gráficos 300 DPI** em `06_entregaveis/figuras/`:
   - por serviço elegível: painel **2×2**:
     - **A:** série mensal (`t=-12..+12`) com `t=0` marcado; tratado vs comparador (e, para volume, taxa por 100 mil ou contagem com offset, conforme desfecho);
     - **B:** distância pré/pós/Brasil (comparador nacional fora da macro), mediana/IIQ;
     - **C:** deslocamento intermunicipal e retenção local, pré vs pós;
     - **D:** tempo diagnóstico→RT, pré vs pós/Brasil, **sem linha da Lei dos 60 dias**.
   - **Forest plot consolidado** do DiD em `log1p(km)` com `(exp(β)-1)×100%` e IC95%, por serviço e pooled; destacar perfis estruturais.
   - Figuras de síntese: mapa/tabela por UF/macro (se aprovado; mapas não são obrigatórios), séries agregadas, sensibilidade `-24..-13`.
2. **Manuscrito Markdown** `06_entregaveis/manuscrito.md`: Introdução, Metodologia, Resultados, Discussão por perfis estruturais (**desertos geográficos de alto impacto**, **preenchimento de vazios com `n_pre = 0/1`**, **polos metropolitanos já assistidos**), Limitações, Conclusões, Referências. Sem “câncer de mama” e sem Lei dos 60 dias.
3. **Painel HTML interativo consolidado** `06_entregaveis/painel_interativo.html`: offline, com filtros por UF/macro/serviço e navegação entre visões (resumo, greenfield, distância, fluxos, tempo, sensibilidades), usando Plotly inline ou JS local; incluir notas metodológicas e links relativos para figuras/CSV.
4. **README.md** com ordem de execução, fontes, hashes, versões e reprodução; `requirements.txt`; atualização final do `PLANO_EXECUCAO.md` marcando etapas concluídas.
5. **Revisão final:** conferência de números entre CSV/manuscrito/figuras, checagem de LGPD (sem CNS/identificadores), integridade de links e reprodutibilidade a partir de `src/`.

**Aceite:** figuras 300 DPI e legíveis; manuscrito completo; painel abre offline; todos os números rastreáveis aos CSVs; checklist final preenchido.

---

### Etapa 8 — Encerramento e versionamento

**Ações:** rodar `src/` em ambiente limpo (ou validar hashes), gerar `manifesto_arquivos.csv` com SHA-256 dos entregáveis, atualizar `README.md` e `PLANO_EXECUCAO.md`, e — se autorizado — `git init`, commit inicial e instruções para conectar o GitHub (sem enviar dados brutos/pesados).

---

## 6. Cronograma de gates e paradas

| Gate | Momento | O que será apresentado | Ação necessária |
|---|---|---|---|
| **Gate A** | agora | Auditoria + este plano | Aprovar downloads, instalação e decisões D1–D8 |
| **Gate B** | fim da Etapa 3 | `servicos_greenfield_elegiveis.csv`, `log_projetos_excluidos_greenfield.csv`, auditoria e sobreposições | **Aprovação obrigatória antes de testes finais** |
| **Gate C** | fim da Etapa 5 (recomendado) | QC da base mestra/limpa e geocodificação | Conferência técnica; pode ser dispensado |
| **Gate D** | antes de publicar/versionar | Entregáveis finais e manifesto | Revisão final |

**Regra de execução:** uma etapa por vez; ao final de cada uma, reportar produtos, QC e pendências; só avançar após conferência. Nenhum teste estatístico final antes do Gate B.

---

## 7. Perguntas para aprovação (responder junto com o “aprovado”)

1. **Autoriza** a Etapa 1 (criar `.venv` e instalar os pacotes listados) e os downloads da Etapa 2/4 (SIA faltante + histórico `201201–201906` + cauda `202611/202612`, CNES/ST, CNEFE 2022 e sedes)?
2. **D1:** confirma baixar `202611`/`202612` para fechar `AP_CMP=202610`, se existirem?
3. **D3:** confirma a definição de produção recorrente/`t=0` como “primeiro mês do primeiro bloco com ≥ 2 meses consecutivos ativos, após ignorar meses isolados separados por lacuna > 90 dias”?
4. **D4–D6:** confirma o desenho do DiD (tratados = residentes da macro/região do serviço; comparador = fora da macro; volume com offset populacional; absorção direta = participação do serviço greenfield no total de APACs da área)?
5. **RR:** se o FTP não tiver `ARRR*` para o período, confirma seguir **sem imputar RR**, registrando a limitação e mantendo o comparador nacional sem RR? (Importante: `E2` Boa Vista/RR já está fora da janela `12+12` por `t0` em 2026, mas RR afeta o comparador nacional.)

**Se a resposta for “aprovado” com os padrões acima, inicio pela Etapa 1 e reporto antes de passar à Etapa 2.**

---

## 8. Registro de status

| Item | Status |
|---|---|
| Etapa 0 — Auditoria local | **Concluída** (somente leitura) |
| Gate A — Aprovação do plano | **Aprovado em 31/12/2026** |
| Etapa 1 — Setup | **Concluída** (`.venv` Python 3.12 + stack; pastas e scripts) |
| Etapa 2 — SIA-AR | **Concluída** (4.355 DBC convertidos; 1.132.463 APACs na coorte; 3.202.740 no bronze) |
| Etapa 3 — Greenfield | **Concluída** (12 elegíveis; auditoria em `02_greenfield/`) |
| Gate B — Checkpoint greenfield | **Aprovado em 31/12/2026** |
| Etapa 4 — Geocodificação | **Concluída** (CNEFE 27 UFs; 221 CNES; 5 fallbacks sede) |
| Etapa 5 — Base mestra/limpa | **Concluída** (1.132.463 mestra; 1.129.599 limpa; 2.864 excluídas) |
| Etapa 6 — Estatística | **Executada** (12 serviços; HC3, cluster, Poisson, event study, sensibilidades) |
| Etapa 7 — Entregáveis | **Concluída** (figuras 300 dpi, manuscrito, painel HTML) |
| Etapa 8 — Encerramento | **Concluída** (manifesto SHA-256; README; árvore pronta para GitHub) |

---

## 9. Achados que exigem atenção especial (resumo executivo)

- **Dados SIA locais não cobrem 27 UFs:** RR ausente em todo o período; AP só a partir de `202512`; AC a partir de `202106`; SE a partir de `202008`; cinco lacunas pontuais. O acervo precisa ser completado antes da Etapa 3.
- **Histórico pré-2019 ausente:** sem ele não é possível auditar “zero APAC prévia” com o rigor aprovado nem rodar a sensibilidade `-24..-13` para os primeiros serviços.
- **Mês do arquivo ≠ competência:** a coorte deve ser filtrada por `AP_CMP`; a cauda `202611/202612` é necessária para fechar `202610` com segurança.
- **Nenhuma duplicata exata nos 52 meses já convertidos:** a unidade “cada linha APAC” se sustenta; ainda assim, não deduplicar por CNS.
- **≤ 26 serviços** têm data compatível com `12+12`; o número final será menor após APAC prévia, produção recorrente, inversões e dupla CNES. O Gate B definirá a lista.
- **Casos sensíveis:** `C32`/`C65` (duplo CNES), `C44` (inversão), `C68` (CACON), `C49` (sem atendimento), `C28`/`C29`/`C22` (serviço prévio ou contexto de RT), `E2` (RR, fora da janela).
- **Ambiente:** stack Python ausente; RAM livre baixa (~0,8 GB), exigindo processamento em blocos na Etapa 4; disco suficiente.
