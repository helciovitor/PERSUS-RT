"""CNEFE 2022 -> mediana de lat/lon por CEP8 e CEP5 (Etapa 4).

- Baixa 1 UF por vez do FTP do IBGE, extrai o CSV, processa com DuckDB em
  streaming/blocos (memory_limit + temp_directory), apaga ZIP e CSV em seguida.
- Filtros: CEP numérico de 8 dígitos (zero à esquerda) e > 0; latitude
  -34..+6; longitude -74..-28.
- Agrega por cep8 e cep5: mediana de lat, mediana de lon, n_enderecos,
  uf_cnefe (moda) e n_ufs.
- Consolida as 27 UFs; em duplicata interestadual mantém o maior n_enderecos.

Uso:
  python src/s05_cnefe_cep.py            # processa todas as UFs pendentes
  python src/s05_cnefe_cep.py --uf RO    # uma UF específica (teste)
  python src/s05_cnefe_cep.py --consolidar
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import shutil
import sys
import time
import zipfile

import duckdb
import pandas as pd
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE_URL = (
    "https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/"
    "Censo_Demografico_2022/Arquivos_CNEFE/CSV/UF/"
)
UFS = {
    "RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17",
    "MA": "21", "PI": "22", "CE": "23", "RN": "24", "PB": "25", "PE": "26", "AL": "27",
    "SE": "28", "BA": "29", "MG": "31", "ES": "32", "RJ": "33", "SP": "35", "PR": "41",
    "SC": "42", "RS": "43", "MS": "50", "MT": "51", "GO": "52", "DF": "53",
}
OUT = ROOT / "03_territorio_geo"
UF_DIR = OUT / "cnefe_uf"
TMP = ROOT / "data" / "raw" / "cnefe"
UF_DIR.mkdir(parents=True, exist_ok=True)
TMP.mkdir(parents=True, exist_ok=True)


def conectar() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("SET memory_limit='1200MB'")
    con.execute("SET threads=2")
    con.execute(f"SET temp_directory='{(ROOT / 'data' / 'intermediate' / 'duckdb_tmp').as_posix()}'")
    return con


def baixar(uf: str, cod: str) -> pathlib.Path:
    nome = f"{cod}_{uf}.zip"
    p = TMP / nome
    if p.exists() and p.stat().st_size > 0:
        try:
            with zipfile.ZipFile(p) as z:
                if z.testzip() is None:
                    return p
        except Exception:
            pass
    print(f"[{uf}] baixando {nome}...", flush=True)
    with requests.get(BASE_URL + nome, stream=True, timeout=900) as r:
        r.raise_for_status()
        tmp = p.with_suffix(".zip.part")
        with tmp.open("wb") as f:
            for ch in r.iter_content(1 << 20):
                f.write(ch)
        tmp.replace(p)
    print(f"[{uf}] baixado {p.stat().st_size/1e6:.1f} MB", flush=True)
    return p


def agregar(con: duckdb.DuckDBPyConnection, csv_path: pathlib.Path, nivel: int, uf: str) -> pd.DataFrame:
    """nivel=8 agrupa por CEP8; nivel=5 agrupa pelos 5 primeiros dígitos."""
    if nivel == 8:
        chave_expr = "cep8"
        chave = "cep"
    else:
        chave_expr = "left(cep8, 5)"
        chave = "cep5"
    sql = f"""
    WITH filtrado AS (
        SELECT
            {chave_expr} AS cep,
            CAST(LATITUDE AS DOUBLE) AS lat,
            CAST(LONGITUDE AS DOUBLE) AS lon,
            lpad(trim(CAST(COD_UF AS VARCHAR)), 2, '0') AS uf
        FROM (
            SELECT *, lpad(trim(CAST(CEP AS VARCHAR)), 8, '0') AS cep8
            FROM read_csv(
                ?, delim=';', header=true, quote='"', escape='"',
                all_varchar=true, ignore_errors=true, strict_mode=false, nullstr=''
            )
            WHERE CEP IS NOT NULL
        )
        WHERE regexp_matches(cep8, '^[0-9]{{8}}$')
          AND cep8 <> '00000000'
          AND TRY_CAST(LATITUDE AS DOUBLE) BETWEEN -34 AND 6
          AND TRY_CAST(LONGITUDE AS DOUBLE) BETWEEN -74 AND -28
    )
    SELECT
        cep AS {chave},
        median(lat) AS lat_mediana,
        median(lon) AS lon_mediana,
        count(*) AS n_enderecos,
        mode(uf) AS uf_cnefe,
        count(DISTINCT uf) AS n_ufs
    FROM filtrado
    GROUP BY 1
    """
    return con.execute(sql, [str(csv_path)]).df()


def processar_uf(uf: str, cod: str) -> None:
    f8 = UF_DIR / f"{uf}_cep8.parquet"
    f5 = UF_DIR / f"{uf}_cep5.parquet"
    if f8.exists() and f5.exists() and f8.stat().st_size > 0 and f5.stat().st_size > 0:
        print(f"[{uf}] já processada; pulando", flush=True)
        return
    zpath = baixar(uf, cod)
    t0 = time.time()
    csv_path = TMP / f"{cod}_{uf}.csv"
    with zipfile.ZipFile(zpath) as z:
        nomes = [n for n in z.namelist() if n.lower().endswith(".csv")]
        if len(nomes) != 1:
            raise RuntimeError(f"zip {zpath.name} com {len(nomes)} CSVs: {nomes}")
        with z.open(nomes[0]) as src, csv_path.open("wb") as dst:
            shutil.copyfileobj(src, dst, length=1 << 22)
    zpath.unlink(missing_ok=True)
    print(f"[{uf}] CSV {csv_path.stat().st_size/1e6:.0f} MB extraído; agregando...", flush=True)
    try:
        con = conectar()
        d8 = agregar(con, csv_path, 8, uf)
        d8.to_parquet(f8, index=False, compression="zstd")
        del d8
        d5 = agregar(con, csv_path, 5, uf)
        d5.to_parquet(f5, index=False, compression="zstd")
        del d5
        con.close()
    finally:
        csv_path.unlink(missing_ok=True)
    print(f"[{uf}] ok em {time.time()-t0:.0f}s", flush=True)


def processar_uf_chunked(uf: str, cod: str) -> None:
    """UF grande (SP): materializa subset filtrado em Parquet e agrega por
    prefixo do CEP8 (10 buckets), reduzindo memória do median por grupo."""
    f8 = UF_DIR / f"{uf}_cep8.parquet"
    f5 = UF_DIR / f"{uf}_cep5.parquet"
    if f8.exists() and f5.exists() and f8.stat().st_size > 0 and f5.stat().st_size > 0:
        print(f"[{uf}] já processada; pulando", flush=True)
        return
    zpath = baixar(uf, cod)
    t0 = time.time()
    csv_path = TMP / f"{cod}_{uf}.csv"
    with zipfile.ZipFile(zpath) as z:
        nomes = [n for n in z.namelist() if n.lower().endswith(".csv")]
        with z.open(nomes[0]) as src, csv_path.open("wb") as dst:
            shutil.copyfileobj(src, dst, length=1 << 22)
    zpath.unlink(missing_ok=True)
    print(f"[{uf}] CSV {csv_path.stat().st_size/1e6:.0f} MB extraído; compactando...", flush=True)
    compact = TMP / f"{cod}_{uf}_filtrado.parquet"
    con = duckdb.connect()
    con.execute("SET memory_limit='2200MB'")
    con.execute("SET threads=1")
    con.execute("SET preserve_insertion_order=false")
    con.execute(f"SET temp_directory='{(ROOT / 'data' / 'intermediate' / 'duckdb_tmp').as_posix()}'")
    try:
        con.execute(
            """
            COPY (
                SELECT cep8, CAST(LATITUDE AS DOUBLE) AS lat, CAST(LONGITUDE AS DOUBLE) AS lon,
                       lpad(trim(CAST(COD_UF AS VARCHAR)), 2, '0') AS uf
                FROM (
                    SELECT *, lpad(trim(CAST(CEP AS VARCHAR)), 8, '0') AS cep8
                    FROM read_csv(
                        ?, delim=';', header=true, quote='"', escape='"',
                        all_varchar=true, ignore_errors=true, strict_mode=false, nullstr=''
                    )
                    WHERE CEP IS NOT NULL
                )
                WHERE regexp_matches(cep8, '^[0-9]{8}$') AND cep8 <> '00000000'
                  AND TRY_CAST(LATITUDE AS DOUBLE) BETWEEN -34 AND 6
                  AND TRY_CAST(LONGITUDE AS DOUBLE) BETWEEN -74 AND -28
            ) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)
            """,
            [str(csv_path), str(compact)],
        )
        csv_path.unlink(missing_ok=True)
        print(f"[{uf}] subset compacto {compact.stat().st_size/1e6:.0f} MB; agregando por bucket...", flush=True)
        d8s, d5s = [], []
        for pref in "0123456789":
            q8 = f"""
                SELECT cep8 AS cep, median(lat) AS lat_mediana, median(lon) AS lon_mediana,
                       count(*) AS n_enderecos, mode(uf) AS uf_cnefe, count(DISTINCT uf) AS n_ufs
                FROM read_parquet('{compact.as_posix()}')
                WHERE left(cep8, 1) = '{pref}'
                GROUP BY 1
            """
            d8s.append(con.execute(q8).df())
            q5 = f"""
                SELECT left(cep8, 5) AS cep5, median(lat) AS lat_mediana, median(lon) AS lon_mediana,
                       count(*) AS n_enderecos, mode(uf) AS uf_cnefe, count(DISTINCT uf) AS n_ufs
                FROM read_parquet('{compact.as_posix()}')
                WHERE left(cep8, 1) = '{pref}'
                GROUP BY 1
            """
            d5s.append(con.execute(q5).df())
            print(f"[{uf}] bucket {pref} ok ({time.time()-t0:.0f}s)", flush=True)
        pd.concat(d8s, ignore_index=True).to_parquet(f8, index=False, compression="zstd")
        pd.concat(d5s, ignore_index=True).to_parquet(f5, index=False, compression="zstd")
    finally:
        csv_path.unlink(missing_ok=True)
        compact.unlink(missing_ok=True)
        con.close()
    print(f"[{uf}] chunked ok em {time.time()-t0:.0f}s", flush=True)


def consolidar() -> None:
    con = conectar()
    glob8 = (UF_DIR / "*_cep8.parquet").as_posix()
    glob5 = (UF_DIR / "*_cep5.parquet").as_posix()
    present = sorted(p.name.split("_")[0] for p in UF_DIR.glob("*_cep8.parquet"))
    print(f"UFs processadas: {len(present)} -> {', '.join(present)}", flush=True)

    con.execute(f"""
        CREATE OR REPLACE TABLE cep8 AS
        SELECT *, row_number() OVER (PARTITION BY cep ORDER BY n_enderecos DESC) AS rn
        FROM read_parquet('{glob8}')
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE cep5 AS
        SELECT *, row_number() OVER (PARTITION BY cep5 ORDER BY n_enderecos DESC) AS rn
        FROM read_parquet('{glob5}')
    """)
    dup8 = con.execute("SELECT count(*) FROM cep8 WHERE rn > 1").fetchone()[0]
    dup5 = con.execute("SELECT count(*) FROM cep5 WHERE rn > 1").fetchone()[0]
    print("duplicatas interestaduais cep8:", dup8, "cep5:", dup5, flush=True)
    con.execute(f"""
        COPY (
            SELECT 'cep8' AS nivel, cep, lat_mediana, lon_mediana,
                   n_enderecos, uf_cnefe, n_ufs
            FROM cep8 WHERE rn = 1
            UNION ALL
            SELECT 'cep5' AS nivel, cep5 AS cep, lat_mediana, lon_mediana,
                   n_enderecos, uf_cnefe, n_ufs
            FROM cep5 WHERE rn = 1
            ORDER BY nivel, cep
        ) TO '{(OUT / 'ceps_brasil_latlon.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.execute(f"""
        COPY (SELECT * EXCLUDE (rn) FROM cep8 WHERE rn = 1 ORDER BY cep)
        TO '{(OUT / 'ceps_brasil_cep8.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.execute(f"""
        COPY (SELECT * EXCLUDE (rn) FROM cep5 WHERE rn = 1 ORDER BY cep5)
        TO '{(OUT / 'ceps_brasil_cep5.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.execute(f"""
        COPY (
            SELECT * FROM (
                SELECT 'cep8' nivel, cep, uf_cnefe, n_enderecos FROM cep8 WHERE rn > 1
                UNION ALL
                SELECT 'cep5' nivel, cep5 cep, uf_cnefe, n_enderecos FROM cep5 WHERE rn > 1
            ) ORDER BY nivel, cep
        ) TO '{(OUT / 'ceps_duplicados_interestaduais.csv').as_posix()}' (HEADER, DELIMITER ',')
    """)
    qc = []
    def add(item, val): qc.append({"item": item, "valor": val})
    add("ufs_processadas", len(present))
    add("ufs_faltantes", ",".join(sorted(set(UFS) - set(present))))
    add("cep8_unicos", con.execute("SELECT count(*) FROM cep8 WHERE rn=1").fetchone()[0])
    add("cep5_unicos", con.execute("SELECT count(*) FROM cep5 WHERE rn=1").fetchone()[0])
    add("cep8_dup_interestadual_descartados", dup8)
    add("cep5_dup_interestadual_descartados", dup5)
    add("lat_min_cep8", con.execute("SELECT min(lat_mediana) FROM cep8 WHERE rn=1").fetchone()[0])
    add("lat_max_cep8", con.execute("SELECT max(lat_mediana) FROM cep8 WHERE rn=1").fetchone()[0])
    add("lon_min_cep8", con.execute("SELECT min(lon_mediana) FROM cep8 WHERE rn=1").fetchone()[0])
    add("lon_max_cep8", con.execute("SELECT max(lon_mediana) FROM cep8 WHERE rn=1").fetchone()[0])
    with (OUT / "qc_cnefe.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["item", "valor"]); w.writeheader(); w.writerows(qc)
    for r in qc:
        print(r)
    con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uf", help="processa apenas uma UF (sigla)")
    ap.add_argument("--consolidar", action="store_true")
    ap.add_argument("--chunked", action="store_true", help="processamento em buckets (UFs grandes)")
    args = ap.parse_args()
    if args.uf:
        uf = args.uf.upper()
        if args.chunked or uf == "SP":
            processar_uf_chunked(uf, UFS[uf])
        else:
            processar_uf(uf, UFS[uf])
        return 0
    if not args.consolidar:
        for uf, cod in UFS.items():
            processar_uf(uf, cod)
    consolidar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
