"""Converte AR*.dbc do SIA-AR para Parquet por arquivo (bronze).

- Fonte: dbc/ (201901-202610) + data/raw/sia_ar/hist/ (201201-201906).
- pyreaddbc não lê caminhos com acento; copiamos cada DBC para um diretório
  temporário ASCII antes de converter.
- Retomável: pula Parquet já existente e não vazio.
"""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import sys
import tempfile
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

import pandas as pd
import pyreaddbc
from dbfread import DBF

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "01_sia_ar" / "por_arquivo"
OUT.mkdir(parents=True, exist_ok=True)
TMP_BASE = pathlib.Path(tempfile.gettempdir()) / "opencode" / "dbc_conv"


def descobrir() -> list[pathlib.Path]:
    fontes: dict[str, pathlib.Path] = {}
    for pasta in [ROOT / "dbc", ROOT / "data" / "raw" / "sia_ar" / "hist"]:
        if not pasta.exists():
            continue
        for p in sorted(pasta.glob("AR*.dbc")):
            m = re.fullmatch(r"AR([A-Z]{2})(\d{4})\.dbc", p.name, re.I)
            if not m:
                continue
            comp = "20" + m.group(2)
            if not ("201201" <= comp <= "202610"):
                continue
            # dbc/ tem prioridade se houver duplicata de nome
            fontes.setdefault(p.name.upper(), p)
    return [fontes[k] for k in sorted(fontes)]


def converter(p: pathlib.Path) -> tuple[str, str, int]:
    name = p.name.upper()
    dst = OUT / (p.stem.upper() + ".parquet")
    if dst.exists() and dst.stat().st_size > 0:
        return name, "skip", 0
    m = re.fullmatch(r"AR([A-Z]{2})(\d{4})\.dbc", name, re.I)
    if not m:
        return name, "nome_invalido", 0
    uf, yymm = m.group(1), m.group(2)
    work = TMP_BASE / f"pid{os.getpid()}"
    work.mkdir(parents=True, exist_ok=True)
    tmp_in = work / name
    tmp_out = work / (p.stem.upper() + ".dbf")
    dbf = None
    try:
        shutil.copy2(p, tmp_in)
        pyreaddbc.dbc2dbf(str(tmp_in), str(tmp_out))
        dbf = DBF(str(tmp_out), load=False, encoding="latin1")
        campos = list(dbf.field_names)
        rows = list(dbf)
        df = pd.DataFrame(rows)
        if len(df) == 0:
            # arquivo vazio é válido; grava parquet vazio com metadados
            df = pd.DataFrame(columns=campos)
        df.insert(0, "linha_origem", range(1, len(df) + 1))
        df["arquivo_origem"] = name
        df["uf_arquivo"] = uf
        df["competencia_arquivo"] = "20" + yymm
        df.to_parquet(dst, index=False, engine="pyarrow", compression="zstd")
        return name, "ok", len(df)
    except Exception as e:  # noqa: BLE001
        return name, "ERRO: " + repr(e) + " | " + traceback.format_exc(limit=2).replace("\n", " "), 0
    finally:
        for f in (tmp_in, tmp_out):
            try:
                if f.exists():
                    f.unlink()
            except Exception:
                pass


def main() -> int:
    arquivos = descobrir()
    print(f"DBCs AR descobertos: {len(arquivos)}", flush=True)
    erros: list[tuple[str, str]] = []
    total = 0
    with ProcessPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(converter, p): p for p in arquivos}
        for i, fut in enumerate(as_completed(futs), 1):
            nome, status, n = fut.result()
            if status.startswith("ERRO"):
                erros.append((nome, status))
            total += n
            if i % 200 == 0 or i == len(futs):
                print(f"{i}/{len(futs)}; linhas_novas={total}; erros={len(erros)}", flush=True)
    if erros:
        import csv

        with (ROOT / "logs" / "conversao_sia_ar_erros.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["arquivo", "erro"])
            w.writerows(erros)
        print(f"ERROS: {len(erros)}", flush=True)
        return 1
    print("conversão concluída", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
