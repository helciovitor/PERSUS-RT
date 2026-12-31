# QC CNES de destino / CEP (Etapa 4)

**Insumos:** 221 CNES de destino únicos da coorte `ar_apac`; 100 projetos PER/SUS (CNES principal e secundário) para priorizar o CEP físico de radioterapia; CNES/ST do FTP DataSUS (snapshot mais recente `202611`; para quatro CNES ausentes, snapshots anteriores `2512`/`2212`/`2112`); ficha HTML do CNES para os casos não localizados no CNEFE.  
**Saída:** `03_territorio_geo/cnes_destino_geo.parquet`, `03_territorio_geo/qc_cnes.csv`.

## Universo e fontes

| Item | Valor |
|---|---:|
| CNES na tabela (destino + CNES de projetos v4) | 250 |
| CNES de destino da coorte | 221 |
| CNES de destino marcados como PER/SUS (qualquer dos 100 projetos) | 71 |
| Fonte do CEP: `v4_cep_radioterapia` | 98 CNES |
| Fonte do CEP: `CNES_ST_2611` | 143 |
| Fonte do CEP: `CNES_ST_2212` / `2512` / `2112` | 2 / 1 / 1 |
| Fonte do CEP: `SEDE_MUNICIPAL` | 5 |
| Geocodificação final: `cep8` / `cep5` / `Sede_municipal` | 225 / 20 / 5 |
| `flag_fallback_sede` | 5 |
| `flag_ficha_html` | 5 (5 consultas) |
| `flag_cep_uf_divergente` | 0 |
| Sem coordenada | 0 |

- **CEP físico de RT preservado:** 98 dos 100 CNES de projetos tiveram o CEP de radioterapia da v4 aceito diretamente no CNEFE (CEP8 ou CEP5, UF compatível). Os dois restantes (`0010510`/C5 e `0013633`/C68) não geocodificaram nem por CEP8 nem por CEP5, nem pelo CNES/ST nem pela ficha HTML, e caíram para a sede municipal.
- **Ficha HTML:** usada apenas nos 5 CNES cujo CEP principal não foi encontrado no CNEFE; em todos, a ficha repetiu o mesmo CEP sem correspondência no CNEFE, resultando em fallback para sede.
- **Fallback de sede (5 CNES):** `0010510` (DF, C5), `0013633` (PR, C68), `2082187` (SP), `4586298` (SE), `9672427` (CE). Nesses CNES, as APACs de destino usam o centroide/sede municipal como aproximação; estão marcadas por `flag_fallback_sede_dest`.
- **Duplo CNES:** C32 (`0003859`/`0003921`) e C65 (`2301318`/`4578732`) foram mapeados pelo CEP de RT do projeto; o CEP de RT é usado para ambos os CNES do projeto, sem sobrescrever pelo CEP administrativo.
- **Múltiplos projetos no mesmo CNES:** quando há CEPs de RT distintos, foi priorizado o projeto em que o CNES é principal e registrado `CEP_RT_multiplos_projetos` em `observacoes`; conflitos são listados no parquet.

> Nenhum CEP de destino foi aceito com UF divergente do município do CNES. Como os CNES de destino da coorte são 221 e todos foram encontrados em algum snapshot ST, não houve fallback por CNES ausente.
