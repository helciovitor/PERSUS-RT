"""Geocodificação dos CNES de destino (Etapa 4).

Prioridade:
- PER/SUS (qualquer um dos 100 projetos, CNES principal ou secundário):
  CEP físico de radioterapia da v4 (validado no CNEFE; cep8 -> cep5).
- Demais CNES: CEP do CNES/ST (snapshot mais recente; se ausente, anterior).
Cascata em caso de CEP inválido/não geocodificável:
  CEP principal -> (para PER/SUS, tenta CNES/ST) -> ficha HTML do CNES -> sede municipal.
Validação: CEP8 no CNEFE com UF compatível; se não houver, CEP5 com UF compatível.
Nunca sobrescreve o CEP físico de RT do PER/SUS quando ele é validado.
Saída: 03_territorio_geo/cnes_destino_geo.parquet + qc_cnes.md/csv.
"""
from __future__ import annotations

import csv
import pathlib
import re
import sys
import time

import duckdb
import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "03_territorio_geo"
UF_COD = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
    "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
    "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
    "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF",
}


def limpar_cep(v: object) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    d = re.sub(r"\D", "", str(v))
    if not d:
        return ""
    d = d.zfill(8)
    if len(d) != 8 or d == "00000000":
        return ""
    return d


class CepLookup:
    def __init__(self) -> None:
        self.c8 = pd.read_parquet(OUT / "ceps_brasil_cep8.parquet").astype({"cep": str})
        self.c5 = pd.read_parquet(OUT / "ceps_brasil_cep5.parquet").astype({"cep5": str})
        self.m8 = self.c8.set_index("cep").to_dict("index")
        self.m5 = self.c5.set_index("cep5").to_dict("index")

    def resolver(self, cep: str, uf_cod: str) -> dict:
        """Retorna status: cep8 | cep5 | uf_divergente | nao_encontrado."""
        if not cep:
            return {"status": "invalido"}
        r = self.m8.get(cep)
        if r is not None:
            if str(r["uf_cnefe"]).zfill(2) == uf_cod:
                return {"status": "cep8", "cep_usado": cep, "lat": r["lat_mediana"],
                        "lon": r["lon_mediana"], "n": int(r["n_enderecos"]), "uf_ok": True}
            return {"status": "uf_divergente", "cep_usado": cep, "lat": r["lat_mediana"],
                    "lon": r["lon_mediana"], "n": int(r["n_enderecos"]), "uf_ok": False,
                    "uf_cnefe": r["uf_cnefe"]}
        r5 = self.m5.get(cep[:5])
        if r5 is not None:
            if str(r5["uf_cnefe"]).zfill(2) == uf_cod:
                return {"status": "cep5", "cep_usado": cep[:5], "lat": r5["lat_mediana"],
                        "lon": r5["lon_mediana"], "n": int(r5["n_enderecos"]), "uf_ok": True}
            return {"status": "uf_divergente", "cep_usado": cep[:5], "lat": r5["lat_mediana"],
                    "lon": r5["lon_mediana"], "n": int(r5["n_enderecos"]), "uf_ok": False,
                    "uf_cnefe": r5["uf_cnefe"]}
        return {"status": "nao_encontrado"}


def fetch_ficha(ibge6: str, cnes: str) -> dict:
    url = f"https://cnes2.datasus.gov.br/Exibe_Ficha_Estabelecimento.asp?VCo_Unidade={ibge6}{cnes}"
    for tentativa in range(1, 3):
        try:
            r = requests.get(url, timeout=90)
            r.raise_for_status()
            r.encoding = "latin1"
            txt = re.sub(r"\s+", " ", BeautifulSoup(r.text, "lxml").get_text(" "))
            m = re.search(
                r"Bairro:\s*CEP:\s*Munic[^:]*:\s*UF:\s*(.*?)\s+(\d{8})\s+([A-ZÀ-Ü\s'\-\.]+?)\s*-\s*IBGE\s*-\s*(\d{6})\s*([A-Z]{2})",
                txt,
            )
            cnpj = re.search(r"CNPJ:\s*(\d{14})", txt)
            if m:
                return {"ok": True, "bairro": m.group(1).strip(), "cep": m.group(2),
                        "municipio": m.group(3).strip(), "ibge6": m.group(4), "uf": m.group(5),
                        "cnpj": cnpj.group(1) if cnpj else ""}
            # fallback: primeiro CEP de 8 dígitos após "CEP:"
            i = txt.find("CEP:")
            if i >= 0:
                m2 = re.search(r"(\d{8})", txt[i:i + 260])
                if m2:
                    return {"ok": True, "cep": m2.group(1), "cnpj": cnpj.group(1) if cnpj else ""}
            return {"ok": False}
        except Exception as e:  # noqa: BLE001
            if tentativa == 2:
                return {"ok": False, "erro": str(e)[:120]}
            time.sleep(3)
    return {"ok": False}


def main() -> int:
    con = duckdb.connect(str(ROOT / "data" / "intermediate" / "sia_ar.duckdb"), read_only=True)
    dest = con.execute(
        "SELECT AP_CODUNI AS cnes, mode(AP_UFMUN) AS cod_municipio, count(*) AS n_apac "
        "FROM ar_apac GROUP BY 1"
    ).df()
    con.close()

    v4 = pd.read_csv(ROOT / "persus1_projetos_pesquisa_v4_macro.csv", dtype=str, keep_default_na=False)
    st = pd.read_parquet(OUT / "cnes_st_consolidado.parquet").astype(str)
    st["cnes"] = st["CNES"].str.strip().str.zfill(7)
    # se houver mais de um registro, preferir snapshot mais recente
    st["_ord"] = st["fonte_snapshot"].str.extract(r"(\d{4})")[0].astype(int)
    st = st.sort_values("_ord", ascending=False).drop_duplicates("cnes")
    stmap = st.set_index("cnes").to_dict("index")

    mun = pd.read_parquet(OUT / "municipios_geo.parquet")
    munmap = mun.set_index("cod_municipio").to_dict("index")
    lookup = CepLookup()

    # mapa CNES -> projetos v4 (principal e secundário)
    proj_map: dict[str, list[dict]] = {}
    for _, r in v4.iterrows():
        for campo in ("cnes", "cnes_secundario_ou_associado"):
            c = str(r[campo]).strip()
            if not c:
                continue
            c = c.zfill(7)
            proj_map.setdefault(c, []).append({
                "id": r["id_projeto_persus"], "principal": campo == "cnes",
                "cep": r["cep_radioterapia"], "end": r["endereco_unidade_rt"],
                "municipio": r["ibge_mun6"], "uf": r["uf"],
            })

    dest_map = dest.set_index("cnes").to_dict("index")
    todos = sorted(set(dest_map) | set(proj_map))
    rows = []
    n_ficha = 0
    for cnes in todos:
        projs = proj_map.get(cnes, [])
        persus = len(projs) > 0
        d = dest_map.get(cnes, {})
        cod_mun = str(d.get("cod_municipio", "")).strip()
        if not cod_mun and projs:
            cod_mun = str(projs[0]["municipio"]).strip()
        uf_cod = cod_mun[:2] if len(cod_mun) >= 2 else ""
        uf_sigla = UF_COD.get(uf_cod, "")
        id_proj = "|".join(sorted({p["id"] for p in projs}))
        # CEP RT: preferir projeto em que o CNES é principal; registrar conflitos
        ceps_rt = []
        for p in sorted(projs, key=lambda x: (not x["principal"], x["id"])):
            c = limpar_cep(p["cep"])
            if c and c not in ceps_rt:
                ceps_rt.append(c)
        cep_rt = ceps_rt[0] if ceps_rt else ""
        cep_rt_conflito = "|".join(ceps_rt) if len(ceps_rt) > 1 else ""
        st_rec = stmap.get(cnes)
        cep_st = limpar_cep(st_rec.get("COD_CEP")) if st_rec else ""
        fonte_st = str(st_rec.get("fonte_snapshot", "")) if st_rec else ""
        if st_rec and str(st_rec.get("uf_snapshot", "")) != uf_sigla and uf_sigla:
            pass  # não bloqueia; UF vem do município SIA
        cep_st_uf_div = False

        obs = []
        if cep_rt_conflito:
            obs.append(f"CEP_RT_multiplos_projetos={cep_rt_conflito}")

        escolhido = None
        fonte_cep = ""
        flag_uf_div = False
        flag_nao_encontrado = False
        flag_ficha = False
        tentativas = []

        def tentar(cep: str, fonte: str, uf: str, registrar_div: bool = True) -> dict | None:
            nonlocal flag_uf_div, flag_nao_encontrado
            res = lookup.resolver(cep, uf)
            tentativas.append(f"{fonte}:{cep or 'vazio'}->{res['status']}")
            if res["status"] == "cep8":
                return {**res, "fonte_cep": fonte, "cep_informado": cep}
            if res["status"] == "cep5":
                return {**res, "fonte_cep": fonte, "cep_informado": cep}
            if res["status"] == "uf_divergente":
                if registrar_div:
                    flag_uf_div = True
                obs.append(f"CEP_{fonte}={cep}_UF_CNEFE={res.get('uf_cnefe')}_!=_{uf}")
                return None
            if res["status"] == "nao_encontrado":
                flag_nao_encontrado = True
            return None

        if persus and cep_rt:
            escolhido = tentar(cep_rt, "v4_cep_radioterapia", uf_cod)
            if escolhido:
                fonte_cep = "v4_cep_radioterapia"
        if escolhido is None and (not persus) and cep_st:
            escolhido = tentar(cep_st, fonte_st or "CNES_ST", uf_cod)
            if escolhido:
                fonte_cep = fonte_st or "CNES_ST"
        if escolhido is None and persus and cep_st:
            # cascata para PER/SUS: CNES/ST antes de ficha/sede
            escolhido = tentar(cep_st, (fonte_st or "CNES_ST") + "_fallback", uf_cod)
            if escolhido:
                fonte_cep = (fonte_st or "CNES_ST") + "_fallback"
        if escolhido is None:
            # ficha HTML (ausente/divergente/não encontrado)
            f = fetch_ficha(cod_mun, cnes)
            n_ficha += 1
            if f.get("ok"):
                flag_ficha = True
                cep_f = limpar_cep(f.get("cep"))
                obs.append(f"FICHA_HTML_CEP={cep_f}" + (f";CNPJ={f.get('cnpj')}" if f.get("cnpj") else ""))
                if cep_f:
                    escolhido = tentar(cep_f, "FICHA_HTML", uf_cod)
                    if escolhido:
                        fonte_cep = "FICHA_HTML"
            else:
                obs.append("FICHA_HTML_falhou")

        if escolhido is not None:
            row = {
                "cnes": cnes, "cod_municipio_destino": cod_mun, "uf_destino": uf_sigla,
                "cep_informado": escolhido["cep_informado"], "fonte_cep": fonte_cep,
                "cep8": escolhido["cep_informado"] if escolhido["status"] == "cep8" else "",
                "cep5": escolhido["cep_informado"][:5],
                "cep_usado": escolhido["cep_usado"],
                "lat_destino": float(escolhido["lat"]), "lon_destino": float(escolhido["lon"]),
                "fonte_geo": "cep8" if escolhido["status"] == "cep8" else "cep5",
                "n_enderecos_cep": escolhido["n"],
            }
            fallback_sede = False
        else:
            # sede municipal
            m = munmap.get(cod_mun, {})
            if not m:
                raise RuntimeError(f"município {cod_mun} ausente para CNES {cnes}")
            row = {
                "cnes": cnes, "cod_municipio_destino": cod_mun, "uf_destino": uf_sigla,
                "cep_informado": cep_rt or cep_st, "fonte_cep": "SEDE_MUNICIPAL",
                "cep8": "", "cep5": "", "cep_usado": "",
                "lat_destino": float(m["latitude"]), "lon_destino": float(m["longitude"]),
                "fonte_geo": "Sede_municipal", "n_enderecos_cep": 0,
            }
            fonte_cep = "SEDE_MUNICIPAL"
            fallback_sede = True

        row.update({
            "uf_destino": uf_sigla,
            "flag_destino_persus": bool(persus),
            "id_projeto_persus": id_proj,
            "flag_cep_uf_divergente": flag_uf_div,
            "flag_cep_nao_encontrado": flag_nao_encontrado,
            "flag_fallback_sede": fallback_sede,
            "flag_ficha_html": flag_ficha,
            "n_apac": int(d.get("n_apac", 0)),
            "tentativas": " | ".join(tentativas),
            "observacoes": "; ".join(obs),
        })
        rows.append(row)

    df = pd.DataFrame(rows)
    df.to_parquet(OUT / "cnes_destino_geo.parquet", index=False, compression="zstd")

    qc = []
    def add(item, val): qc.append({"item": item, "valor": val})
    add("cnes_total", len(df))
    add("cnes_destino_coorte", int(df["n_apac"].gt(0).sum()))
    add("cnes_persus_qualquer", int(df["flag_destino_persus"].sum()))
    add("cnes_destino_persus", int((df["flag_destino_persus"] & df["n_apac"].gt(0)).sum()))
    add("fonte_geo_cep8", int(df["fonte_geo"].eq("cep8").sum()))
    add("fonte_geo_cep5", int(df["fonte_geo"].eq("cep5").sum()))
    add("fonte_geo_sede", int(df["fonte_geo"].eq("Sede_municipal").sum()))
    add("flag_fallback_sede", int(df["flag_fallback_sede"].sum()))
    add("flag_cep_uf_divergente", int(df["flag_cep_uf_divergente"].sum()))
    add("flag_cep_nao_encontrado", int(df["flag_cep_nao_encontrado"].sum()))
    add("flag_ficha_html", int(df["flag_ficha_html"].sum()))
    add("consultas_ficha_html", n_ficha)
    add("fontes_cep", df["fonte_cep"].value_counts().to_dict())
    add("sem_coordenada", int(df["lat_destino"].isna().sum()))
    with (OUT / "qc_cnes.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["item", "valor"]); w.writeheader(); w.writerows(qc)
    for r in qc:
        print(r)
    print("\nFallback sede:")
    print(df[df["flag_fallback_sede"]][["cnes", "uf_destino", "cod_municipio_destino", "cep_informado", "id_projeto_persus", "tentativas"]].to_string(index=False))
    print("\nUF divergente:")
    print(df[df["flag_cep_uf_divergente"]][["cnes", "uf_destino", "cep_informado", "fonte_cep", "tentativas"]].to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
