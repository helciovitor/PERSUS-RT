"""Baixa o histórico SIA-AR (201201-201906) que falta no acervo local.

Fonte: ftp://ftp.datasus.gov.br/dissemin/publicos/SIASUS/200801_/Dados/
Usa o listing já salvo em 00_auditoria/ftp_sia_ar_listing.csv.
Retomável: ignora arquivos já presentes e válidos.
"""
from __future__ import annotations

import csv
import ftplib
import io
import pathlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = pathlib.Path(__file__).resolve().parents[1]
LISTING = ROOT / "00_auditoria" / "ftp_sia_ar_listing.csv"
DEST = ROOT / "data" / "raw" / "sia_ar" / "hist"
DEST.mkdir(parents=True, exist_ok=True)

HOST = "ftp.datasus.gov.br"
REMOTE_DIR = "/dissemin/publicos/SIASUS/200801_/Dados/"


def precisa(nome: str, size: int) -> bool:
    comp = "20" + nome[4:8]
    if not ("201201" <= comp <= "201906"):
        return False
    p = DEST / nome
    if p.exists() and p.stat().st_size == size:
        return False
    return True


def baixar(item: tuple[str, int]) -> tuple[str, str]:
    nome, size = item
    last = ""
    for tentativa in range(1, 5):
        try:
            ftp = ftplib.FTP(HOST, timeout=90)
            ftp.login()
            ftp.cwd(REMOTE_DIR)
            tmp = DEST / (nome + ".part")
            with tmp.open("wb") as f:
                ftp.retrbinary(f"RETR {nome}", f.write, blocksize=1 << 16)
            ftp.quit()
            if tmp.stat().st_size != size:
                raise IOError(f"tamanho {tmp.stat().st_size} != {size}")
            tmp.replace(DEST / nome)
            return nome, "ok"
        except Exception as e:  # noqa: BLE001
            last = f"tentativa {tentativa}: {e}"
            time.sleep(2 * tentativa)
    return nome, "ERRO: " + last


def main() -> int:
    with LISTING.open(encoding="utf-8") as f:
        rows = [(r["arquivo"], int(r["bytes"])) for r in csv.DictReader(f)]
    pend = [x for x in rows if precisa(*x)]
    print(f"histórico a baixar: {len(pend)} arquivos ({sum(s for _, s in pend)/1e6:.1f} MB)", flush=True)
    if not pend:
        return 0
    erros = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(baixar, item) for item in pend]
        for i, fut in enumerate(as_completed(futs), 1):
            nome, status = fut.result()
            if status != "ok":
                erros.append((nome, status))
            if i % 100 == 0 or i == len(futs):
                print(f"{i}/{len(futs)} concluídos; erros={len(erros)}", flush=True)
    if erros:
        with (ROOT / "logs" / "download_sia_ar_erros.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["arquivo", "erro"])
            w.writerows(erros)
        print(f"ERROS: {len(erros)}; ver logs/download_sia_ar_erros.csv", flush=True)
        return 1
    print("download histórico concluído", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
