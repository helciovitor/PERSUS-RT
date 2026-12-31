"""Sedes municipais (kelvins/municipios-brasileiros) + mapa oficial -> Parquet.

Saída: 03_territorio_geo/municipios_geo.parquet
Campos: cod_municipio, uf, nome_ibge, latitude, longitude, fonte,
        cod_regiao_saude, cod_macrorregiao_saude, populacao_ibge_2022.
"""
from __future__ import annotations

import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "03_territorio_geo"
RAW = ROOT / "data" / "raw" / "sedes" / "municipios.csv"

UF_COD = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
    "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
    "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
    "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF",
}


def main() -> int:
    k = pd.read_csv(RAW, dtype=str)
    k["cod_municipio"] = k["codigo_ibge"].str[:6]
    k["uf"] = k["codigo_uf"].map(UF_COD)
    k["latitude"] = pd.to_numeric(k["latitude"], errors="coerce")
    k["longitude"] = pd.to_numeric(k["longitude"], errors="coerce")
    macro = pd.read_csv(ROOT / "macrorregioes_municipios.csv", dtype=str, keep_default_na=False)
    m = macro.merge(
        k[["cod_municipio", "uf", "latitude", "longitude", "nome"]],
        left_on="Codigo Municipio", right_on="cod_municipio", how="left", validate="one_to_one",
    )
    m = m.drop(columns=["cod_municipio"])
    m = m.rename(columns={
        "Codigo Municipio": "cod_municipio",
        "Codigo Regiao de Saude": "cod_regiao_saude",
        "Codigo Macrorregiao de Saude": "cod_macrorregiao_saude",
        "Populacao Estimada IBGE 2022": "populacao_ibge_2022",
        "nome": "nome_ibge",
    })
    geo = m[["cod_municipio", "uf", "nome_ibge", "latitude", "longitude",
             "cod_regiao_saude", "cod_macrorregiao_saude", "populacao_ibge_2022"]].copy()
    geo["fonte"] = "kelvins/municipios-brasileiros; malha/sede municipal"
    # o CSV usa ponto como separador de milhar brasileiro (ex.: "2.817.381")
    geo["populacao_ibge_2022"] = pd.to_numeric(
        geo["populacao_ibge_2022"].astype(str).str.replace(".", "", regex=False), errors="coerce"
    )
    # fallback documentado se faltar coordenada
    faltam = geo["latitude"].isna() | geo["longitude"].isna()
    if faltam.any():
        geo.loc[faltam, "fonte"] = "Sem coordenada; fallback pendente"
    geo.to_parquet(OUT / "municipios_geo.parquet", index=False, compression="zstd")
    print("municípios:", len(geo), "faltam coord:", int(faltam.sum()),
          "lat", (geo.latitude.min(), geo.latitude.max()),
          "lon", (geo.longitude.min(), geo.longitude.max()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
