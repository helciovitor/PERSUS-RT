"""Consolida os Parquets por arquivo em bronze e coorte analítica (201907-202610).

Saídas:
- data/intermediate/sia_ar.duckdb (tabelas ar_bronze, ar_apac)
- 01_sia_ar/ar_apac_bronze.parquet (201201-202610, todas as colunas)
- 01_sia_ar/ar_apac.parquet (coorte 201907-202610, colunas analíticas)
- 01_sia_ar/qc_sia_ar.csv / qc_sia_ar.md
"""
from __future__ import annotations

import csv
import pathlib
import sys

import duckdb

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "01_sia_ar"
DB = ROOT / "data" / "intermediate" / "sia_ar.duckdb"
DB.parent.mkdir(parents=True, exist_ok=True)


def conectar() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(DB))
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=4")
    con.execute(f"SET temp_directory='{(ROOT / 'data' / 'intermediate' / 'duckdb_tmp').as_posix()}'")
    return con


def main() -> int:
    con = conectar()
    glob = (ROOT / "01_sia_ar" / "por_arquivo" / "*.parquet").as_posix()
    print("Lendo Parquets por arquivo...", flush=True)
    con.execute(f"""
        CREATE OR REPLACE TABLE ar_bronze AS
        SELECT * FROM read_parquet('{glob}', union_by_name=true)
    """)
    print("ar_bronze:", con.execute("SELECT count(*) FROM ar_bronze").fetchone()[0], flush=True)

    cols = {r[0]: r[1] for r in con.execute("DESCRIBE ar_bronze").fetchall()}
    # normaliza competência para texto de 6 dígitos
    con.execute("""
        CREATE OR REPLACE TABLE ar_apac AS
        SELECT
            lpad(CAST(AP_CMP AS VARCHAR), 6, '0') AS ap_cmp,
            AP_CODUNI, AP_AUTORIZ, AP_UFMUN, AP_MUNPCN, AP_CEPPCN, AP_CNSPCN,
            AP_COIDADE, AP_NUIDADE, AP_SEXO, AP_RACACOR, AP_PRIPAL,
            AP_CIDPRI, AP_CIDCAS, AP_CIDSEC, AR_CID10, AR_ESTADI,
            AR_DTIDEN, AR_DTINTR, AP_DTINIC, AP_DTFIM, AP_VL_AP,
            AP_TPUPS, AP_TIPPRE, AP_CATEND, AP_MOTSAI,
            CASE left(AP_UFMUN, 2)
                WHEN '11' THEN 'RO' WHEN '12' THEN 'AC' WHEN '13' THEN 'AM' WHEN '14' THEN 'RR'
                WHEN '15' THEN 'PA' WHEN '16' THEN 'AP' WHEN '17' THEN 'TO' WHEN '21' THEN 'MA'
                WHEN '22' THEN 'PI' WHEN '23' THEN 'CE' WHEN '24' THEN 'RN' WHEN '25' THEN 'PB'
                WHEN '26' THEN 'PE' WHEN '27' THEN 'AL' WHEN '28' THEN 'SE' WHEN '29' THEN 'BA'
                WHEN '31' THEN 'MG' WHEN '32' THEN 'ES' WHEN '33' THEN 'RJ' WHEN '35' THEN 'SP'
                WHEN '41' THEN 'PR' WHEN '42' THEN 'SC' WHEN '43' THEN 'RS' WHEN '50' THEN 'MS'
                WHEN '51' THEN 'MT' WHEN '52' THEN 'GO' WHEN '53' THEN 'DF' ELSE NULL
            END AS uf_estab,
            uf_arquivo, competencia_arquivo, arquivo_origem, linha_origem
        FROM ar_bronze
        WHERE lpad(CAST(AP_CMP AS VARCHAR), 6, '0') BETWEEN '201907' AND '202610'
    """)
    n = con.execute("SELECT count(*) FROM ar_apac").fetchone()[0]
    print("ar_apac:", n, flush=True)

    print("Gravando Parquets...", flush=True)
    con.execute(f"""
        COPY (SELECT * FROM ar_bronze ORDER BY lpad(CAST(AP_CMP AS VARCHAR), 6, '0'), uf_arquivo, arquivo_origem, linha_origem)
        TO '{(OUT / 'ar_apac_bronze.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.execute(f"""
        COPY (SELECT * FROM ar_apac ORDER BY ap_cmp, uf_estab, arquivo_origem, linha_origem)
        TO '{(OUT / 'ar_apac.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    qc: list[dict] = []

    def add(item: str, valor) -> None:
        qc.append({"item": item, "valor": valor})

    add("linhas_bronze_201201_202610", con.execute("SELECT count(*) FROM ar_bronze").fetchone()[0])
    add("linhas_coorte_201907_202610", n)
    add("competencias_coorte", con.execute("SELECT count(DISTINCT ap_cmp) FROM ar_apac").fetchone()[0])
    add("min_ap_cmp", con.execute("SELECT min(ap_cmp) FROM ar_apac").fetchone()[0])
    add("max_ap_cmp", con.execute("SELECT max(ap_cmp) FROM ar_apac").fetchone()[0])
    add("ufs_estabelecimento_coorte", con.execute("SELECT count(DISTINCT uf_estab) FROM ar_apac").fetchone()[0])
    add("ufs_arquivo_coorte", con.execute("SELECT count(DISTINCT uf_arquivo) FROM ar_apac").fetchone()[0])
    add("ap_cmp_diferente_arquivo", con.execute("SELECT count(*) FROM ar_apac WHERE ap_cmp <> competencia_arquivo").fetchone()[0])
    add("ap_cmp_anterior_arquivo", con.execute("SELECT count(*) FROM ar_apac WHERE ap_cmp < competencia_arquivo").fetchone()[0])
    add("ap_cmp_posterior_arquivo", con.execute("SELECT count(*) FROM ar_apac WHERE ap_cmp > competencia_arquivo").fetchone()[0])
    add("ap_ufmun_uf_difere_arquivo", con.execute("SELECT count(*) FROM ar_apac WHERE uf_estab <> uf_arquivo").fetchone()[0])
    add("uf_estab_nulo", con.execute("SELECT count(*) FROM ar_apac WHERE uf_estab IS NULL").fetchone()[0])
    add("ap_coduni_nao_7dig", con.execute("SELECT count(*) FROM ar_apac WHERE NOT regexp_matches(AP_CODUNI, '^[0-9]{7}$')").fetchone()[0])
    add("ap_ufmun_nao_6dig", con.execute("SELECT count(*) FROM ar_apac WHERE NOT regexp_matches(AP_UFMUN, '^[0-9]{6}$')").fetchone()[0])
    add("ap_munpcn_nao_6dig", con.execute("SELECT count(*) FROM ar_apac WHERE NOT regexp_matches(AP_MUNPCN, '^[0-9]{6}$')").fetchone()[0])
    add("cid_primario_vazio", con.execute("SELECT count(*) FROM ar_apac WHERE AP_CIDPRI IS NULL OR trim(AP_CIDPRI)=''").fetchone()[0])

    # duplicatas exatas e por chave (sem CNS)
    # Se a chave ampla (inclui AP_AUTORIZ) é única, não há duplicata exata.
    dup_exact = con.execute("""
        SELECT count(*) - count(DISTINCT (
            AP_AUTORIZ, AP_CODUNI, ap_cmp, AP_CNSPCN, AP_DTINIC, AP_DTFIM,
            AP_CEPPCN, AP_MUNPCN, AR_DTINTR, AR_DTIDEN, AP_VL_AP, AR_ESTADI, AP_CIDPRI
        ))
        FROM ar_apac
    """).fetchone()[0]
    add("duplicatas_exatas_linhas_excedentes_chave_amplia", dup_exact)
    add("ap_autoriz_distintos", con.execute("SELECT count(DISTINCT AP_AUTORIZ) FROM ar_apac").fetchone()[0])
    add("ap_autoriz_vazio", con.execute("SELECT count(*) FROM ar_apac WHERE AP_AUTORIZ IS NULL OR trim(AP_AUTORIZ)=''").fetchone()[0])
    dup_key = con.execute("""
        SELECT coalesce(sum(c - 1), 0) FROM (
            SELECT count(*) c FROM ar_apac GROUP BY AP_AUTORIZ, AP_CODUNI, ap_cmp HAVING count(*) > 1
        )
    """).fetchone()[0]
    add("duplicatas_chave_autoriz_coduni_cmp", dup_key)
    cns_grupos = con.execute("""
        SELECT count(*) FROM (
            SELECT 1 FROM ar_apac GROUP BY AP_CNSPCN, AP_CODUNI, ap_cmp, AP_DTINIC, AP_DTFIM HAVING count(*) > 1
        )
    """).fetchone()[0]
    cns_linhas = con.execute("""
        SELECT coalesce(sum(c), 0) FROM (
            SELECT count(*) c FROM ar_apac GROUP BY AP_CNSPCN, AP_CODUNI, ap_cmp, AP_DTINIC, AP_DTFIM HAVING count(*) > 1
        )
    """).fetchone()[0]
    add("grupos_mesmo_cns_cnes_cmp_datas_nao_dedup", cns_grupos)
    add("linhas_em_grupos_mesmo_cns_cnes_cmp_datas_nao_dedup", cns_linhas)
    add("cns_vazio", con.execute("SELECT count(*) FROM ar_apac WHERE AP_CNSPCN IS NULL OR trim(AP_CNSPCN)=''").fetchone()[0])

    # cobertura por competência e UF (arquivo) contra grade 27 x 88
    con.execute("""
        CREATE OR REPLACE TABLE cobertura_uf_mes AS
        WITH ufs AS (SELECT unnest(['AC','AL','AM','AP','BA','CE','DF','ES','GO','MA','MG','MS','MT','PA','PB','PE','PI','PR','RJ','RN','RO','RR','RS','SC','SE','SP','TO']) AS uf),
        meses AS (
            SELECT strftime(d, '%Y%m') AS ap_cmp
            FROM range(DATE '2019-07-01', DATE '2026-11-01', INTERVAL 1 MONTH) t(d)
        ),
        grade AS (SELECT uf, ap_cmp FROM ufs CROSS JOIN meses),
        obs AS (
            SELECT uf_arquivo AS uf, ap_cmp, count(*) AS linhas
            FROM ar_apac GROUP BY 1,2
        )
        SELECT g.uf, g.ap_cmp, coalesce(o.linhas, 0) AS linhas
        FROM grade g LEFT JOIN obs o USING (uf, ap_cmp)
    """)
    add("celulas_uf_mes_grade", con.execute("SELECT count(*) FROM cobertura_uf_mes").fetchone()[0])
    add("celulas_uf_mes_com_linhas", con.execute("SELECT count(*) FROM cobertura_uf_mes WHERE linhas > 0").fetchone()[0])
    add("celulas_uf_mes_zero", con.execute("SELECT count(*) FROM cobertura_uf_mes WHERE linhas = 0").fetchone()[0])
    add("competencias_com_27_ufs_com_linhas", con.execute("SELECT count(*) FROM (SELECT ap_cmp FROM cobertura_uf_mes GROUP BY 1 HAVING count(*) FILTER (WHERE linhas > 0) = 27)").fetchone()[0])
    add("ufs_com_88_meses_com_linhas", con.execute("SELECT count(*) FROM (SELECT uf FROM cobertura_uf_mes GROUP BY 1 HAVING count(*) FILTER (WHERE linhas > 0) = 88)").fetchone()[0])

    # grava QC
    with (OUT / "qc_sia_ar.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["item", "valor"])
        w.writeheader()
        w.writerows(qc)
    con.execute(f"COPY (SELECT * FROM cobertura_uf_mes ORDER BY ap_cmp, uf) TO '{(OUT / 'cobertura_uf_mes.csv').as_posix()}' (HEADER, DELIMITER ',')")
    con.execute(f"COPY (SELECT ap_cmp, uf_estab, count(*) linhas FROM ar_apac GROUP BY 1,2 ORDER BY 1,2) TO '{(OUT / 'contagem_ap_cmp_uf_estab.csv').as_posix()}' (HEADER, DELIMITER ',')")
    con.execute(f"COPY (SELECT ap_cmp, competencia_arquivo, count(*) linhas FROM ar_apac GROUP BY 1,2 ORDER BY 1,2) TO '{(OUT / 'ap_cmp_vs_arquivo.csv').as_posix()}' (HEADER, DELIMITER ',')")

    linhas = ["# QC SIA-AR — coorte 201907–202610", ""]
    linhas += ["| Item | Valor |", "|---|---:|"]
    linhas += [f"| {r['item']} | {r['valor']} |" for r in qc]
    (OUT / "qc_sia_ar.md").write_text("\n".join(linhas), encoding="utf-8")
    for r in qc:
        print(r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
