"""CNES/ST -> CEP dos estabelecimentos de destino (Etapa 4).

- Lista os CNES de destino únicos da coorte SIA-AR (AP_CODUNI).
- Baixa o snapshot ST mais recente (202611) por UF do FTP do DataSUS, converte
  DBC->DBF com pyreaddbc e mantém apenas os CNES de interesse.
- Para CNES ausentes no snapshot recente, busca snapshots anteriores.
- Ficha HTML do CNES é usada apenas para auditoria de ausentes/divergentes.
"""
from __future__ import annotations

import csv
import ftplib
import pathlib
import shutil
import sys
import tempfile
import time

import duckdb
import pandas as pd
import pyreaddbc
from dbfread import DBF

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "cnes_st"
OUT = ROOT / "03_territorio_geo"
RAW.mkdir(parents=True, exist_ok=True)

HOST = "ftp.datasus.gov.br"
ST_DIR = "/dissemin/publicos/CNES/200508_/Dados/ST/"
UFS = ["AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT",
       "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"]
CAMPOS = ["CNES", "CODUFMUN", "COD_CEP", "CPF_CNPJ", "PF_PJ", "CNPJ_MAN", "REGSAUDE",
          "TP_UNID", "NATUREZA", "VINC_SUS", "COMPETEN", "DT_ATUAL", "NAT_JUR"]


UF_COD = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
    "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
    "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
    "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF",
}


def cnes_destino() -> list[str]:
    con = duckdb.connect(str(ROOT / "data" / "intermediate" / "sia_ar.duckdb"), read_only=True)
    rows = con.execute("SELECT DISTINCT AP_CODUNI FROM ar_apac ORDER BY 1").fetchall()
    con.close()
    return [r[0] for r in rows]


def cnes_uf() -> dict[str, str]:
    con = duckdb.connect(str(ROOT / "data" / "intermediate" / "sia_ar.duckdb"), read_only=True)
    rows = con.execute(
        "SELECT AP_CODUNI, mode(left(AP_UFMUN, 2)) FROM ar_apac GROUP BY 1"
    ).fetchall()
    con.close()
    return {c: UF_COD.get(u, "") for c, u in rows}


def coletar_uf(ym: str, uf: str, alvo: set[str], work: pathlib.Path) -> pd.DataFrame:
    arquivos = baixar_snapshot(ym, [uf])
    out = []
    for p in arquivos:
        try:
            df = ler_dbc(p, work)
        except Exception as e:  # noqa: BLE001
            print(f"  ERRO lendo {p.name}: {e}", flush=True)
            continue
        df = df[df["CNES"].astype(str).str.strip().isin(alvo)].copy()
        if len(df):
            df["uf_snapshot"] = uf
            df["fonte_snapshot"] = f"CNES_ST_{ym}"
            out.append(df[[c for c in CAMPOS if c in df.columns] + ["uf_snapshot", "fonte_snapshot"]])
            print(f"  {uf} {ym}: {len(df)} CNES alvo", flush=True)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def baixar_snapshot(ym: str, ufs: list[str]) -> list[pathlib.Path]:
    arquivos = []
    for uf in ufs:
        nome = f"ST{uf}{ym}.dbc"
        dst = RAW / nome
        if dst.exists() and dst.stat().st_size > 0:
            arquivos.append(dst)
            continue
        for tentativa in range(1, 4):
            try:
                ftp = ftplib.FTP(HOST, timeout=120)
                ftp.login()
                ftp.cwd(ST_DIR)
                tmp = dst.with_suffix(".part")
                with tmp.open("wb") as f:
                    ftp.retrbinary(f"RETR {nome}", f.write, blocksize=1 << 16)
                ftp.quit()
                if tmp.stat().st_size == 0:
                    raise IOError("arquivo vazio")
                tmp.replace(dst)
                arquivos.append(dst)
                break
            except Exception as e:  # noqa: BLE001
                print(f"  erro {nome} tentativa {tentativa}: {e}", flush=True)
                time.sleep(2 * tentativa)
    return arquivos


def ler_dbc(p: pathlib.Path, work: pathlib.Path) -> pd.DataFrame:
    tmp_in = work / p.name
    tmp_out = work / (p.stem + ".dbf")
    shutil.copy2(p, tmp_in)
    if tmp_out.exists():
        tmp_out.unlink()
    pyreaddbc.dbc2dbf(str(tmp_in), str(tmp_out))
    t = DBF(str(tmp_out), load=False, encoding="latin1")
    df = pd.DataFrame(list(t))
    for f in (tmp_in, tmp_out):
        try:
            f.unlink()
        except Exception:
            pass
    return df


def coletar(ym: str, alvo: set[str], work: pathlib.Path) -> pd.DataFrame:
    out = []
    for p in baixar_snapshot(ym, UFS):
        uf = p.name[2:4]
        try:
            df = ler_dbc(p, work)
        except Exception as e:  # noqa: BLE001
            print(f"  ERRO lendo {p.name}: {e}", flush=True)
            continue
        df = df[df["CNES"].astype(str).str.strip().isin(alvo)].copy()
        if len(df):
            df["uf_snapshot"] = uf
            df["fonte_snapshot"] = f"CNES_ST_{ym}"
            out.append(df[[c for c in CAMPOS if c in df.columns] + ["uf_snapshot", "fonte_snapshot"]])
            print(f"  {uf} {ym}: {len(df)} CNES alvo", flush=True)
    if not out:
        return pd.DataFrame()
    return pd.concat(out, ignore_index=True)


def main() -> int:
    alvo = set(cnes_destino())
    print(f"CNES de destino únicos: {len(alvo)}", flush=True)
    work = pathlib.Path(tempfile.gettempdir()) / "opencode" / "cnes_st_work"
    work.mkdir(parents=True, exist_ok=True)

    snap_recente = OUT / "cnes_st_202611.parquet"
    if snap_recente.exists():
        df = pd.read_parquet(snap_recente).astype(str)
        print("snapshot 202611 já coletado:", len(df), flush=True)
    else:
        df = coletar("2611", alvo, work)
        df.to_parquet(snap_recente, index=False, compression="zstd")
        print("snapshot 202611:", len(df), flush=True)

    faltantes = sorted(alvo - set(df["CNES"].astype(str)))
    print("faltantes no 202611:", faltantes, flush=True)
    mapa_uf = cnes_uf()
    anteriores = []
    for ym in ["2610", "2512", "2412", "2312", "2212", "2112", "2012", "1912", "1910", "1907"]:
        if not faltantes:
            break
        print(f"buscando faltantes em {ym}: {faltantes}", flush=True)
        por_uf: dict[str, set[str]] = {}
        for c in faltantes:
            por_uf.setdefault(mapa_uf.get(c, ""), set()).add(c)
        for uf, alvos in por_uf.items():
            if not uf:
                continue
            d = coletar_uf(ym, uf, alvos, work)
            if len(d):
                anteriores.append(d)
                faltantes = sorted(set(faltantes) - set(d["CNES"].astype(str)))
    if anteriores:
        # um registro por CNES: snapshot mais recente primeiro
        ant = pd.concat(anteriores, ignore_index=True)
        ant = ant.drop_duplicates("CNES", keep="first")
        pd.concat([df, ant], ignore_index=True).to_parquet(
            OUT / "cnes_st_consolidado.parquet", index=False, compression="zstd"
        )
    else:
        df.to_parquet(OUT / "cnes_st_consolidado.parquet", index=False, compression="zstd")
    print("ainda faltantes:", faltantes, flush=True)
    (OUT / "cnes_st_faltantes_snapshot.txt").write_text("\n".join(faltantes), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
