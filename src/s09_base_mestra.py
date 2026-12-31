"""Base mestra e base limpa (Etapa 5).

- Coorte: APACs 201907-202610 (1 linha por APAC; sem dedup por CNS).
- Território: AP_MUNPCN (origem) e AP_UFMUN (destino) -> código, UF, região,
  macrorregião; códigos históricos do DF (530xxx) -> 530010.
- Geocodificação em cascata:
  * origem: AP_CEPPCN -> cep8 -> cep5 -> Sede municipal;
  * destino: CNES de destino geocodificado na Etapa 4 (CEP RT validado/CNES-ST/
    ficha) -> cep8/cep5/sede já resolvidos em cnes_destino_geo.parquet.
- Fluxos por códigos; flags; Haversine em pares únicos (R=6371.0088 km) e
  dist_haversine_km_corrigido = 1.3x (apenas registro).
- mestra = todas as linhas; limpa = exclui flag_cep_discordante_ou_outlier e
  flag_mun_sem_match (4 linhas de município ignorado 310000/350000).
"""
from __future__ import annotations

import csv
import pathlib
import sys

import duckdb
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SIA = ROOT / "data" / "intermediate" / "sia_ar.duckdb"
GEO = ROOT / "03_territorio_geo"
OUT = ROOT / "04_base_geocodificada"
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    con = duckdb.connect()
    con.execute("SET memory_limit='2200MB'")
    con.execute("SET threads=2")
    con.execute("SET preserve_insertion_order=false")
    con.execute(f"SET temp_directory='{(ROOT / 'data' / 'intermediate' / 'duckdb_tmp').as_posix()}'")

    mun = pd.read_parquet(GEO / "municipios_geo.parquet").copy()
    mun["cod_municipio"] = mun["cod_municipio"].astype(str)
    mun["uf_cod"] = mun["cod_municipio"].str[:2]
    mun_map = mun[["cod_municipio", "uf", "uf_cod", "cod_regiao_saude", "cod_macrorregiao_saude",
                   "latitude", "longitude"]].rename(columns={"uf": "uf_sigla", "latitude": "lat_sede",
                                                               "longitude": "lon_sede"})
    con.register("mun_map", mun_map)

    cnes = pd.read_parquet(GEO / "cnes_destino_geo.parquet").copy()
    cnes["cnes"] = cnes["cnes"].astype(str)
    cnes["flag_destino_persus"] = cnes["flag_destino_persus"].astype(bool)
    cnes = cnes.rename(columns={
        "cep_informado": "cep_destino_informado", "cep_usado": "cep_destino_usado",
        "fonte_cep": "fonte_cep_destino", "lat_destino": "lat_dest_cnes",
        "lon_destino": "lon_dest_cnes", "fonte_geo": "fonte_geo_destino_cnes",
        "flag_cep_uf_divergente": "flag_cep_uf_divergente_dest",
        "flag_cep_nao_encontrado": "flag_cep_nao_encontrado_dest",
        "flag_fallback_sede": "flag_fallback_sede_dest",
        "flag_ficha_html": "flag_ficha_html_dest",
        "id_projeto_persus": "id_projeto_destino_persus",
    })
    con.register("cnes_geo", cnes[[
        "cnes", "cep_destino_informado", "cep_destino_usado", "fonte_cep_destino",
        "lat_dest_cnes", "lon_dest_cnes", "fonte_geo_destino_cnes",
        "flag_cep_uf_divergente_dest", "flag_cep_nao_encontrado_dest",
        "flag_fallback_sede_dest", "flag_ficha_html_dest", "flag_destino_persus",
        "id_projeto_destino_persus", "n_enderecos_cep",
    ]])
    green = pd.read_csv(ROOT / "02_greenfield" / "servicos_greenfield_elegiveis.csv", dtype=str, keep_default_na=False)
    green_cnes = set(green["cnes_executor"].str.zfill(7)) | {c for c in green["cnes"].str.zfill(7)}
    con.register("green_cnes", pd.DataFrame({"cnes": sorted(green_cnes)}))
    con.register("servicos_greenfield_elegiveis", green)

    c8 = (GEO / "ceps_brasil_cep8.parquet").as_posix()
    c5 = (GEO / "ceps_brasil_cep5.parquet").as_posix()
    sia = (ROOT / "01_sia_ar" / "ar_apac.parquet").as_posix()

    print("montando base...", flush=True)
    con.execute(f"""
        CREATE OR REPLACE TABLE pre AS
        WITH a AS (
            SELECT
                ap_cmp, AP_AUTORIZ, AP_CODUNI, AP_UFMUN, AP_MUNPCN, AP_CEPPCN,
                AP_PRIPAL, AP_CIDPRI, AR_CID10, AR_ESTADI, AP_COIDADE, AP_NUIDADE,
                AP_SEXO, AP_RACACOR, AP_VL_AP, AR_DTIDEN, AR_DTINTR, AP_DTINIC, AP_DTFIM,
                uf_estab, uf_arquivo, competencia_arquivo, arquivo_origem, linha_origem,
                CASE WHEN left(AP_MUNPCN, 3) = '530' THEN '530010' ELSE AP_MUNPCN END AS mun_orig,
                CASE WHEN left(AP_UFMUN, 3) = '530' THEN '530010' ELSE AP_UFMUN END AS mun_dest,
                lpad(regexp_replace(AP_CEPPCN, '[^0-9]', '', 'g'), 8, '0') AS cep_orig,
                (left(AP_MUNPCN, 3) = '530' AND AP_MUNPCN <> '530010') AS df_orig_normalizado,
                (left(AP_UFMUN, 3) = '530' AND AP_UFMUN <> '530010') AS df_dest_normalizado
            FROM read_parquet('{sia}')
        )
        SELECT
            a.*,
            o.uf_sigla AS uf_origem, o.uf_cod AS uf_cod_origem,
            o.cod_regiao_saude AS cod_regiao_origem, o.cod_macrorregiao_saude AS cod_macro_origem,
            o.lat_sede AS lat_sede_origem, o.lon_sede AS lon_sede_origem,
            d.uf_sigla AS uf_destino, d.cod_regiao_saude AS cod_regiao_destino,
            d.cod_macrorregiao_saude AS cod_macro_destino,
            d.lat_sede AS lat_sede_destino, d.lon_sede AS lon_sede_destino,
            (o.cod_municipio IS NULL OR d.cod_municipio IS NULL) AS flag_mun_sem_match,
            -- origem CEP
            o8.cep AS o_cep8, o8.lat_mediana AS o_lat8, o8.lon_mediana AS o_lon8,
            o8.uf_cnefe AS o_uf8, o8.n_enderecos AS o_n8,
            o5.cep5 AS o_cep5, o5.lat_mediana AS o_lat5, o5.lon_mediana AS o_lon5,
            o5.uf_cnefe AS o_uf5, o5.n_enderecos AS o_n5,
            -- destino CNES
            g.cnes AS cnes_encontrado,
            g.cep_destino_informado, g.cep_destino_usado, g.fonte_cep_destino,
            g.lat_dest_cnes, g.lon_dest_cnes, g.fonte_geo_destino_cnes,
            g.flag_cep_uf_divergente_dest, g.flag_cep_nao_encontrado_dest,
            g.flag_fallback_sede_dest, g.flag_ficha_html_dest,
            coalesce(g.flag_destino_persus, false) AS flag_destino_persus,
            coalesce(g.id_projeto_destino_persus, '') AS id_projeto_destino_persus,
            (gc.cnes IS NOT NULL) AS flag_destino_greenfield
        FROM a
        LEFT JOIN mun_map o ON o.cod_municipio = a.mun_orig
        LEFT JOIN mun_map d ON d.cod_municipio = a.mun_dest
        LEFT JOIN read_parquet('{c8}') o8 ON o8.cep = a.cep_orig
        LEFT JOIN read_parquet('{c5}') o5 ON o5.cep5 = left(a.cep_orig, 5)
        LEFT JOIN cnes_geo g ON g.cnes = a.AP_CODUNI
        LEFT JOIN green_cnes gc ON gc.cnes = a.AP_CODUNI
    """)

    print("derivando geocodificação e fluxos...", flush=True)
    con.execute("""
        CREATE OR REPLACE TABLE pre2 AS
        SELECT
            *,
            CASE WHEN o_cep8 IS NOT NULL THEN 'cep8'
                 WHEN o_cep5 IS NOT NULL THEN 'cep5'
                 ELSE 'Sede_municipal' END AS fonte_geo_origem,
            CASE WHEN o_cep8 IS NOT NULL THEN o_cep8
                 WHEN o_cep5 IS NOT NULL THEN o_cep5
                 ELSE '' END AS cep_origem_usado,
            CASE WHEN o_cep8 IS NOT NULL THEN o_lat8
                 WHEN o_cep5 IS NOT NULL THEN o_lat5
                 ELSE lat_sede_origem END AS lat_origem,
            CASE WHEN o_cep8 IS NOT NULL THEN o_lon8
                 WHEN o_cep5 IS NOT NULL THEN o_lon5
                 ELSE lon_sede_origem END AS lon_origem,
            CASE WHEN o_cep8 IS NOT NULL THEN o_n8
                 WHEN o_cep5 IS NOT NULL THEN o_n5
                 ELSE 0 END AS n_enderecos_origem,
            (o_cep8 IS NULL AND o_cep5 IS NULL) AS flag_cep_nao_encontrado_orig,
            (o_cep8 IS NULL AND o_cep5 IS NULL) AS flag_fallback_sede_origem,
            (
                (o_cep8 IS NOT NULL AND o_uf8 <> uf_cod_origem)
                OR (o_cep8 IS NULL AND o_cep5 IS NOT NULL AND o_uf5 <> uf_cod_origem)
            ) OR coalesce(flag_cep_uf_divergente_dest, false) AS flag_cep_uf_divergente,
            CASE
                WHEN cnes_encontrado IS NULL THEN 'Sede_municipal'
                ELSE fonte_geo_destino_cnes
            END AS fonte_geo_destino,
            CASE WHEN cnes_encontrado IS NULL THEN '' ELSE cep_destino_informado END AS cep_dest_info,
            CASE WHEN cnes_encontrado IS NULL THEN '' ELSE cep_destino_usado END AS cep_dest_usado,
            CASE WHEN cnes_encontrado IS NULL THEN 'SEDE_MUNICIPAL_FALLBACK_CNES_AUSENTE'
                 ELSE fonte_cep_destino END AS fonte_cep_dest_final,
            coalesce(lat_dest_cnes, lat_sede_destino) AS lat_destino,
            coalesce(lon_dest_cnes, lon_sede_destino) AS lon_destino,
            coalesce(flag_cep_nao_encontrado_dest, true) AS flag_cep_nao_encontrado_dest_final,
            coalesce(flag_fallback_sede_dest, true) AS flag_fallback_sede_dest_final,
            CASE
                WHEN flag_mun_sem_match THEN NULL
                WHEN mun_orig = mun_dest THEN 'Intra-municipal'
                WHEN cod_regiao_origem = cod_regiao_destino THEN 'Intra-regional'
                WHEN cod_macro_origem = cod_macro_destino THEN 'Intra-macrorregional'
                WHEN left(mun_orig, 2) = left(mun_dest, 2) THEN 'Inter-macrorregional (mesma UF)'
                ELSE 'Interestadual'
            END AS tipo_fluxo
        FROM pre
    """)

    print("calculando Haversine em pares únicos...", flush=True)
    con.execute("""
        CREATE OR REPLACE TABLE pares AS
        SELECT lat_origem, lon_origem, lat_destino, lon_destino,
               2 * 6371.0088 * asin(sqrt(
                   power(sin(radians(lat_destino - lat_origem) / 2), 2)
                   + cos(radians(lat_origem)) * cos(radians(lat_destino))
                     * power(sin(radians(lon_destino - lon_origem) / 2), 2)
               )) AS dist_haversine_km
        FROM (
            SELECT DISTINCT lat_origem, lon_origem, lat_destino, lon_destino
            FROM pre2
            WHERE lat_origem IS NOT NULL AND lon_origem IS NOT NULL
              AND lat_destino IS NOT NULL AND lon_destino IS NOT NULL
        )
    """)
    n_pares = con.execute("SELECT count(*) FROM pares").fetchone()[0]
    print("pares únicos:", n_pares, flush=True)

    con.execute("""
        CREATE OR REPLACE TABLE mestra AS
        SELECT
            p.ap_cmp, p.AP_AUTORIZ, p.AP_CODUNI, p.AP_UFMUN, p.AP_MUNPCN, p.AP_CEPPCN,
            p.mun_orig AS cod_municipio_origem, p.mun_dest AS cod_municipio_destino,
            p.uf_origem, p.uf_destino,
            p.cod_regiao_origem, p.cod_macro_origem, p.cod_regiao_destino, p.cod_macro_destino,
            p.cep_orig, p.cep_origem_usado, p.fonte_geo_origem, p.lat_origem, p.lon_origem,
            p.n_enderecos_origem,
            p.cep_dest_info AS cep_destino_informado, p.cep_dest_usado AS cep_destino_usado,
            p.fonte_cep_dest_final AS fonte_cep_destino, p.fonte_geo_destino,
            p.lat_destino, p.lon_destino,
            p.tipo_fluxo,
            p.flag_destino_persus, p.flag_destino_greenfield,
            p.id_projeto_destino_persus,
            (SELECT string_agg(g.id_projeto_persus, '|')
               FROM servicos_greenfield_elegiveis g
              WHERE lpad(g.cnes_executor, 7, '0') = p.AP_CODUNI) AS id_projeto_destino_greenfield,
            h.dist_haversine_km,
            h.dist_haversine_km * 1.3 AS dist_haversine_km_corrigido,
            (coalesce(p.flag_cep_uf_divergente, false)
             OR (p.tipo_fluxo = 'Intra-municipal' AND h.dist_haversine_km > 100)
             OR h.dist_haversine_km > 2500) AS flag_cep_discordante_ou_outlier,
            coalesce(p.flag_cep_uf_divergente, false) AS flag_cep_uf_divergente,
            coalesce(p.tipo_fluxo = 'Intra-municipal' AND h.dist_haversine_km > 100, false) AS flag_intra_mun_gt100km,
            coalesce(h.dist_haversine_km > 2500, false) AS flag_outlier_gt2500km,
            p.flag_mun_sem_match,
            p.flag_cep_nao_encontrado_orig, p.flag_fallback_sede_origem,
            p.flag_cep_nao_encontrado_dest_final AS flag_cep_nao_encontrado_dest,
            p.flag_fallback_sede_dest_final AS flag_fallback_sede_dest,
            coalesce(p.flag_ficha_html_dest, false) AS flag_ficha_html_dest,
            p.df_orig_normalizado, p.df_dest_normalizado,
            p.AP_PRIPAL, p.AP_CIDPRI, p.AR_CID10, p.AR_ESTADI, p.AP_COIDADE, p.AP_NUIDADE,
            p.AP_SEXO, p.AP_RACACOR, p.AP_VL_AP, p.AR_DTIDEN, p.AR_DTINTR, p.AP_DTINIC, p.AP_DTFIM,
            p.uf_estab, p.uf_arquivo, p.competencia_arquivo, p.arquivo_origem, p.linha_origem
        FROM pre2 p
        LEFT JOIN pares h
          ON h.lat_origem = p.lat_origem AND h.lon_origem = p.lon_origem
         AND h.lat_destino = p.lat_destino AND h.lon_destino = p.lon_destino
    """)

    print("gravando Parquets...", flush=True)
    con.execute(f"""
        COPY (SELECT * FROM mestra ORDER BY ap_cmp, uf_estab, arquivo_origem, linha_origem)
        TO '{(OUT / 'mestra.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.execute(f"""
        COPY (
            SELECT * FROM mestra
            WHERE NOT flag_cep_discordante_ou_outlier AND NOT flag_mun_sem_match
            ORDER BY ap_cmp, uf_estab, arquivo_origem, linha_origem
        ) TO '{(OUT / 'limpa.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    qc: list[dict] = []
    def add(item, val): qc.append({"item": item, "valor": val})
    add("linhas_mestra", con.execute("SELECT count(*) FROM mestra").fetchone()[0])
    add("linhas_limpa", con.execute("SELECT count(*) FROM mestra WHERE NOT flag_cep_discordante_ou_outlier AND NOT flag_mun_sem_match").fetchone()[0])
    add("pares_unicos_haversine", n_pares)
    add("pares_unicos_nulos", con.execute("SELECT count(*) FROM pares WHERE dist_haversine_km IS NULL").fetchone()[0])
    add("dist_nula_mestra", con.execute("SELECT count(*) FROM mestra WHERE dist_haversine_km IS NULL").fetchone()[0])
    add("df_orig_normalizados", con.execute("SELECT count(*) FROM mestra WHERE df_orig_normalizado").fetchone()[0])
    add("df_dest_normalizados", con.execute("SELECT count(*) FROM mestra WHERE df_dest_normalizado").fetchone()[0])
    add("mun_sem_match", con.execute("SELECT count(*) FROM mestra WHERE flag_mun_sem_match").fetchone()[0])
    for f in ["fonte_geo_origem", "fonte_geo_destino", "fonte_cep_destino", "tipo_fluxo"]:
        rows = con.execute(f"SELECT coalesce({f}, 'NULL'), count(*) FROM mestra GROUP BY 1 ORDER BY 2 DESC").fetchall()
        add(f"dist_{f}", "; ".join(f"{k}={v}" for k, v in rows))
    for f in ["flag_cep_discordante_ou_outlier", "flag_cep_uf_divergente", "flag_intra_mun_gt100km",
              "flag_outlier_gt2500km", "flag_cep_nao_encontrado_orig", "flag_fallback_sede_origem",
              "flag_cep_nao_encontrado_dest", "flag_fallback_sede_dest", "flag_ficha_html_dest",
              "flag_destino_persus", "flag_destino_greenfield"]:
        add(f, con.execute(f"SELECT count(*) FROM mestra WHERE {f}").fetchone()[0])
    for nome, cond in [("mestra", "true"), ("limpa", "NOT flag_cep_discordante_ou_outlier AND NOT flag_mun_sem_match")]:
        r = con.execute(f"""SELECT count(*), round(avg(dist_haversine_km),2), round(median(dist_haversine_km),2),
                                   round(quantile_cont(dist_haversine_km,0.25),2), round(quantile_cont(dist_haversine_km,0.75),2),
                                   round(quantile_cont(dist_haversine_km,0.9),2), round(max(dist_haversine_km),2)
                            FROM mestra WHERE {cond}""").fetchone()
        add(f"dist_{nome}_n_media_mediana_p25_p75_p90_max", " | ".join(str(x) for x in r))
    with (OUT / "qc_base.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["item", "valor"]); w.writeheader(); w.writerows(qc)
    for r in qc:
        print(r)

    # amostra dos excluídos e maiores distâncias
    con.execute(f"""
        COPY (SELECT * FROM mestra WHERE flag_cep_discordante_ou_outlier OR flag_mun_sem_match)
        TO '{(OUT / 'excluidos_limpa.csv').as_posix()}' (HEADER, DELIMITER ',')
    """)
    con.execute(f"""
        COPY (SELECT ap_cmp, AP_CODUNI, cod_municipio_origem, cod_municipio_destino, uf_origem, uf_destino,
                     tipo_fluxo, lat_origem, lon_origem, lat_destino, lon_destino, dist_haversine_km,
                     fonte_geo_origem, fonte_geo_destino, flag_cep_uf_divergente, flag_intra_mun_gt100km,
                     flag_outlier_gt2500km
              FROM mestra ORDER BY dist_haversine_km DESC NULLS LAST LIMIT 100)
        TO '{(OUT / 'maiores_distancias_mestra.csv').as_posix()}' (HEADER, DELIMITER ',')
    """)
    return 0


if __name__ == "__main__":
    sys.exit(main())
