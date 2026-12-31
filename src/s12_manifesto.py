"""Manifesto de entregáveis (Etapa 8): tamanho e SHA-256 dos arquivos finais."""
from __future__ import annotations

import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
ALVOS = [
    ROOT / "06_entregaveis",
    ROOT / "05_estatistica",
    ROOT / "02_greenfield",
    ROOT / "03_territorio_geo",
    ROOT / "04_base_geocodificada",
    ROOT / "01_sia_ar",
]
EXCLUIR_NOMES = {"_test", "por_arquivo", "cnefe_uf"}
EXCLUIR_SUFIXOS = {".log", ".tmp"}


def sha256(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest().upper()


def main() -> int:
    linhas = ["caminho,tamanho_bytes,sha256"]
    for base in ALVOS:
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            if any(part in EXCLUIR_NOMES for part in p.parts):
                continue
            if p.suffix.lower() in EXCLUIR_SUFIXOS:
                continue
            rel = p.relative_to(ROOT).as_posix()
            linhas.append(f"{rel},{p.stat().st_size},{sha256(p)}")
    out = ROOT / "06_entregaveis" / "manifesto_arquivos.csv"
    out.write_text("\n".join(linhas), encoding="utf-8")
    print(f"manifesto: {len(linhas)-1} arquivos -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
