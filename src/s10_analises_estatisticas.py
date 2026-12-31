"""Análises estatísticas finais (Etapa 6) — executar somente após Gate B aprovado.

Semente fixa: 20261231. Unidade: cada linha APAC (sem dedup por CNS).
Desfechos: distância (km), deslocamento intermunicipal/retenção local,
volume em 12 meses (Poisson com offset populacional), tempo diagnóstico->RT.
Janelas: pré t0-12..t0-1; pós t0+1..t0+12; t0 excluído das estimações.
Níveis: macrorregião (tratado = cod_macro_origem == macro do serviço;
comparador = demais macros) e região (tratado = cod_regiao_origem == região;
comparador = fora da macro do serviço).
Sensibilidades: janela -24..-13 (serviços com n_pre<5), erros clusterizados por
município/região, coorte intermunicipal, sobreposições (nenhuma).
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import sys
import time
import zlib
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE = ROOT / "04_base_geocodificada"
GREEN = ROOT / "02_greenfield" / "servicos_greenfield_elegiveis.csv"
OUT_DEFAULT = ROOT / "05_estatistica"
SEED = 20261231
B = 2000


def add_months(ym: str, delta: int) -> str:
    y, m = int(ym[:4]), int(ym[4:6])
    idx = y * 12 + (m - 1) + delta
    return f"{idx // 12:04d}{idx % 12 + 1:02d}"


def rel_meses(ap_cmp: pd.Series, t0: str) -> np.ndarray:
    y = ap_cmp.str[:4].astype(int).to_numpy()
    m = ap_cmp.str[4:6].astype(int).to_numpy()
    return y * 12 + m - (int(t0[:4]) * 12 + int(t0[4:6]))


def desc(x: np.ndarray) -> dict[str, float]:
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return {"n": 0, "mediana": np.nan, "q1": np.nan, "q3": np.nan, "media": np.nan, "p90": np.nan}
    return {
        "n": int(len(x)), "mediana": float(np.median(x)),
        "q1": float(np.quantile(x, 0.25)), "q3": float(np.quantile(x, 0.75)),
        "media": float(np.mean(x)), "p90": float(np.quantile(x, 0.90)),
    }


def boot_median(x: np.ndarray, rng: np.random.Generator, b: int = B) -> np.ndarray:
    """Bootstrap da mediana via estatística de ordem (k ~ Binomial(n, 0.5))."""
    x = np.sort(np.asarray(x, dtype=float))
    n = len(x)
    if n == 0:
        return np.full(b, np.nan)
    k = rng.binomial(n, 0.5, size=b)
    if n % 2 == 1:
        return x[np.clip(k, 0, n - 1)]
    lo = x[np.clip(k - 1, 0, n - 1)]
    hi = x[np.clip(k, 0, n - 1)]
    return (lo + hi) / 2.0


def ic(v: np.ndarray) -> tuple[float, float]:
    v = v[~np.isnan(v)]
    if len(v) == 0:
        return (np.nan, np.nan)
    return (float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975)))


def mwu(x_post: np.ndarray, x_pre: np.ndarray) -> tuple[float, float]:
    x_post = np.asarray(x_post, float); x_pre = np.asarray(x_pre, float)
    x_post = x_post[~np.isnan(x_post)]; x_pre = x_pre[~np.isnan(x_pre)]
    if len(x_post) == 0 or len(x_pre) == 0:
        return (np.nan, np.nan)
    try:
        u, p = stats.mannwhitneyu(x_post, x_pre, alternative="two-sided")
        rb = 2.0 * u / (len(x_post) * len(x_pre)) - 1.0
        return (float(p), float(rb))
    except Exception:
        return (np.nan, np.nan)


def fit_ols_did(y: np.ndarray, trat: np.ndarray, pos: np.ndarray,
                cluster: np.ndarray | None = None, cluster_type: str | None = None) -> dict[str, Any]:
    y = np.asarray(y, float); trat = np.asarray(trat, float); pos = np.asarray(pos, float)
    ok = ~np.isnan(y)
    y, trat, pos = y[ok], trat[ok], pos[ok]
    if len(y) == 0 or trat.sum() == 0 or (trat == 0).sum() == 0 or pos.sum() == 0:
        return {"ok": False, "n": int(len(y))}
    X = np.column_stack([np.ones(len(y)), trat, pos, trat * pos])
    try:
        if cluster is not None:
            groups = pd.Series(cluster[ok])
            res = sm.OLS(y, X).fit(cov_type="cluster", cov_kwds={"groups": groups})
        else:
            res = sm.OLS(y, X).fit(cov_type="HC3")
        b = float(res.params[3]); se = float(res.bse[3]); p = float(res.pvalues[3])
        lo, hi = [float(v) for v in res.conf_int()[3]]
        return {"ok": True, "n": int(len(y)), "beta": b, "se": se, "p": p, "ci_low": lo,
                "ci_high": hi, "t": float(res.tvalues[3])}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "n": int(len(y)), "erro": str(e)[:100]}


def fit_glm_poisson(df_long: pd.DataFrame, treated_label: str | None = None,
                    cluster: bool = False) -> dict[str, Any]:
    d = df_long.dropna(subset=["n", "pop"]).copy()
    if len(d) == 0 or d["trat"].sum() == 0:
        return {"ok": False}
    X = np.column_stack([
        np.ones(len(d)), d["trat"].astype(float), d["pos"].astype(float),
        (d["trat"] * d["pos"]).astype(float),
    ])
    y = d["n"].astype(float).to_numpy()
    offset = np.log(d["pop"].astype(float).clip(lower=1)).to_numpy()
    try:
        model = sm.GLM(y, X, family=sm.families.Poisson(), offset=offset)
        if cluster:
            res = model.fit(cov_type="cluster", cov_kwds={"groups": d["area"].astype(str)})
        else:
            res = model.fit(cov_type="HC3")
        b = float(res.params[3])
        return {
            "ok": True, "n_obs": int(len(d)), "beta": b, "se": float(res.bse[3]),
            "p": float(res.pvalues[3]), "ci_low": float(res.conf_int()[3][0]),
            "ci_high": float(res.conf_int()[3][1]),
            "irr": float(np.exp(b)), "irr_low": float(np.exp(res.conf_int()[3][0])),
            "irr_high": float(np.exp(res.conf_int()[3][1])),
        }
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "erro": str(e)[:100]}


def carregar_base() -> pd.DataFrame:
    cols = ["ap_cmp", "AP_CODUNI", "cod_municipio_origem", "cod_municipio_destino",
            "uf_origem", "uf_destino", "cod_regiao_origem", "cod_macro_origem",
            "tipo_fluxo", "dist_haversine_km", "AR_DTIDEN", "AR_DTINTR",
            "flag_destino_persus", "flag_destino_greenfield", "id_projeto_destino_greenfield"]
    df = pd.read_parquet(BASE / "limpa.parquet", columns=cols)
    for c in ["cod_municipio_origem", "cod_municipio_destino", "cod_regiao_origem",
              "cod_macro_origem", "tipo_fluxo", "ap_cmp", "AP_CODUNI"]:
        df[c] = df[c].astype(str)
    df["ano"] = df["ap_cmp"].str[:4]
    df["intermunicipal"] = (df["tipo_fluxo"] != "Intra-municipal").astype(float)
    df["retencao_local"] = (df["tipo_fluxo"] == "Intra-municipal").astype(float)
    di = pd.to_datetime(df["AR_DTIDEN"], format="%Y%m%d", errors="coerce")
    dt = pd.to_datetime(df["AR_DTINTR"], format="%Y%m%d", errors="coerce")
    dias = (dt - di).dt.days
    cutoff = pd.Timestamp("2026-12-31")
    valido = (di.notna() & dt.notna() & (di >= pd.Timestamp("2000-01-01")) & (dt <= cutoff)
              & (dias >= 0) & (dias <= 1825))
    df["dias"] = dias.where(valido)
    df["tempo_valido"] = valido
    df["dist"] = pd.to_numeric(df["dist_haversine_km"], errors="coerce")
    return df


def resumos_gerais(out: pathlib.Path) -> None:
    """Resumos por base, fluxo, ano, região geográfica (país), UF e macrorregião."""
    con = duckdb.connect()
    con.execute("SET memory_limit='1500MB'")
    macro = pd.read_csv(ROOT / "macrorregioes_municipios.csv", dtype=str, keep_default_na=False)
    mapa = macro[["Codigo Municipio", "Regiao do Pais"]].rename(
        columns={"Codigo Municipio": "cod_mun", "Regiao do Pais": "regiao_pais"})
    con.register("mapa_pais", mapa)
    for nome, arq in [("completa", BASE / "mestra.parquet"), ("limpa", BASE / "limpa.parquet"),
                      ("intermunicipais", BASE / "limpa.parquet")]:
        cond = "true" if nome == "completa" else "NOT flag_cep_discordante_ou_outlier AND NOT flag_mun_sem_match"
        if nome == "intermunicipais":
            cond += " AND tipo_fluxo <> 'Intra-municipal'"
        con.execute(f"""
            CREATE OR REPLACE VIEW v_{nome} AS
            SELECT m.*, p.regiao_pais,
                   TRY_STRPTIME(AR_DTIDEN, '%Y%m%d') AS di,
                   TRY_STRPTIME(AR_DTINTR, '%Y%m%d') AS dt
            FROM read_parquet('{arq.as_posix()}') m
            LEFT JOIN mapa_pais p ON p.cod_mun = m.cod_municipio_origem
            WHERE {cond}
        """)
    # resumo geral
    q = """
        SELECT '{base}' AS base, '{grupo}' AS grupo, '{valor}' AS valor,
               count(*) AS n,
               round(median(dist_haversine_km), 3) AS dist_mediana,
               round(quantile_cont(dist_haversine_km, 0.25), 3) AS dist_p25,
               round(quantile_cont(dist_haversine_km, 0.75), 3) AS dist_p75,
               round(avg(dist_haversine_km), 3) AS dist_media,
               round(quantile_cont(dist_haversine_km, 0.9), 3) AS dist_p90,
               round(100.0 * avg(CASE WHEN tipo_fluxo = 'Intra-municipal' THEN 1 ELSE 0 END), 2) AS pct_intra_municipal,
               round(100.0 * avg(CASE WHEN tipo_fluxo <> 'Intra-municipal' THEN 1 ELSE 0 END), 2) AS pct_intermunicipal,
               round(median(CASE WHEN dt IS NOT NULL AND di IS NOT NULL
                                  AND date_diff('day', di, dt) BETWEEN 0 AND 1825
                                  AND di >= DATE '2000-01-01' AND dt <= DATE '2026-12-31'
                             THEN date_diff('day', di, dt) END), 1) AS tempo_mediana_dias,
               round(quantile_cont(CASE WHEN dt IS NOT NULL AND di IS NOT NULL
                                  AND date_diff('day', di, dt) BETWEEN 0 AND 1825
                                  AND di >= DATE '2000-01-01' AND dt <= DATE '2026-12-31'
                             THEN date_diff('day', di, dt) END, 0.9), 1) AS tempo_p90_dias
        FROM v_{base}
    """
    linhas = []
    for base in ["completa", "limpa", "intermunicipais"]:
        linhas.append(con.execute(q.format(base=base, grupo="geral", valor="Brasil")).fetchone())
    cols = ["base", "grupo", "valor", "n", "dist_mediana", "dist_p25", "dist_p75", "dist_media",
            "dist_p90", "pct_intra_municipal", "pct_intermunicipal", "tempo_mediana_dias", "tempo_p90_dias"]
    pd.DataFrame([dict(zip(cols, r)) for r in linhas]).to_csv(out / "resumo_geral.csv", index=False, encoding="utf-8-sig")

    def grouped(file: str, grupo: str, expr: str) -> None:
        rows = []
        for base in ["completa", "limpa", "intermunicipais"]:
            qq = f"""
                SELECT '{base}' AS base, coalesce({expr}, 'NE') AS valor,
                       count(*) AS n,
                       round(median(dist_haversine_km), 3) AS dist_mediana,
                       round(quantile_cont(dist_haversine_km, 0.25), 3) AS dist_p25,
                       round(quantile_cont(dist_haversine_km, 0.75), 3) AS dist_p75,
                       round(avg(dist_haversine_km), 3) AS dist_media,
                       round(quantile_cont(dist_haversine_km, 0.9), 3) AS dist_p90,
                       round(100.0 * avg(CASE WHEN tipo_fluxo = 'Intra-municipal' THEN 1 ELSE 0 END), 2) AS pct_intra_municipal,
                       round(100.0 * avg(CASE WHEN tipo_fluxo <> 'Intra-municipal' THEN 1 ELSE 0 END), 2) AS pct_intermunicipal,
                       round(median(CASE WHEN dt IS NOT NULL AND di IS NOT NULL
                                          AND date_diff('day', di, dt) BETWEEN 0 AND 1825
                                          AND di >= DATE '2000-01-01' AND dt <= DATE '2026-12-31'
                                     THEN date_diff('day', di, dt) END), 1) AS tempo_mediana_dias
                FROM v_{base} GROUP BY 1,2 ORDER BY 1, n DESC
            """
            for r in con.execute(qq).fetchall():
                rows.append(dict(zip(["base", "valor", "n", "dist_mediana", "dist_p25", "dist_p75",
                                      "dist_media", "dist_p90", "pct_intra_municipal",
                                      "pct_intermunicipal", "tempo_mediana_dias"], r)))
        pd.DataFrame(rows).to_csv(out / file, index=False, encoding="utf-8-sig")

    grouped("resumo_por_tipo_fluxo.csv", "tipo_fluxo", "tipo_fluxo")
    grouped("resumo_por_ano.csv", "ano", "left(ap_cmp,4)")
    grouped("resumo_por_regiao_geografica.csv", "regiao_pais", "regiao_pais")
    grouped("resumo_por_uf.csv", "uf_origem", "uf_origem")
    grouped("resumo_por_macrorregiao.csv", "cod_macro_origem", "cod_macro_origem")
    con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--servicos", nargs="*", help="IDs para testar (padrão: todos)")
    ap.add_argument("--outdir", default=str(OUT_DEFAULT))
    ap.add_argument("--sem-resumos", action="store_true")
    args = ap.parse_args()
    out = pathlib.Path(args.outdir); out.mkdir(parents=True, exist_ok=True)
    t_start = time.time()

    green = pd.read_csv(GREEN, dtype=str, keep_default_na=False)
    if args.servicos:
        green = green[green["id_projeto_persus"].isin(args.servicos)].copy()
    con = duckdb.connect(str(ROOT / "data" / "intermediate" / "sia_ar.duckdb"), read_only=True)
    pop_mun = pd.read_parquet(ROOT / "03_territorio_geo" / "municipios_geo.parquet")
    pop_mun["populacao_ibge_2022"] = pd.to_numeric(pop_mun["populacao_ibge_2022"], errors="coerce")
    pop_macro = pop_mun.groupby("cod_macrorregiao_saude")["populacao_ibge_2022"].sum().to_dict()
    pop_reg = pop_mun.groupby("cod_regiao_saude")["populacao_ibge_2022"].sum().to_dict()
    macro = pd.read_csv(ROOT / "macrorregioes_municipios.csv", dtype=str, keep_default_na=False)
    name_macro = macro.drop_duplicates("Codigo Macrorregiao de Saude").set_index("Codigo Macrorregiao de Saude")["Macrorregiao de Saude"].to_dict()
    name_reg = macro.drop_duplicates("Codigo Regiao de Saude").set_index("Codigo Regiao de Saude")["Regiao de Saude"].to_dict()
    todas_macros = sorted(pop_macro)
    todas_regs = sorted(pop_reg)

    df = carregar_base()
    df_inter = df[df["tipo_fluxo"] != "Intra-municipal"].copy()
    print(f"limpa carregada: {len(df)} linhas; intermunicipais: {len(df_inter)}", flush=True)

    if not args.sem_resumos and not args.servicos:
        resumos_gerais(out)
        print("resumos gerais gravados", flush=True)

    pvp_rows: list[dict] = []
    did_rows: list[dict] = []
    cluster_rows: list[dict] = []
    auc_rows: list[dict] = []
    ev_rows: list[dict] = []
    vol_rows: list[dict] = []
    abs_rows: list[dict] = []
    sens_jan_rows: list[dict] = []

    rng_global = np.random.default_rng(SEED)

    for _, g in green.iterrows():
        idp = g["id_projeto_persus"]; t0 = g["comp_zero_t0"]
        Mg = g["cod_macrorregiao_saude"]; Rg = g["cod_regiao_saude"]
        cnes_g = g["cnes_executor"].zfill(7)
        print(f"\n=== {idp} t0={t0} macro={Mg} reg={Rg} cnes={cnes_g} ===", flush=True)
        t_g = time.time()
        rel = rel_meses(df["ap_cmp"], t0)
        rel_i = rel_meses(df_inter["ap_cmp"], t0)

        for coorte, base_df, rel_arr in [("limpa", df, rel), ("intermunicipais", df_inter, rel_i)]:
            dfx = base_df.copy()
            dfx["rel"] = rel_arr
            for nivel, expr_trat, trat_val in [
                ("macro", "cod_macro_origem", Mg),
                ("regiao", "cod_regiao_origem", Rg),
            ]:
                trat_mask = (dfx[expr_trat].to_numpy() == trat_val)
                comp_mask = (dfx["cod_macro_origem"].to_numpy() != Mg)
                sel = (dfx["rel"].to_numpy() >= -12) & (dfx["rel"].to_numpy() <= 12) & (dfx["rel"].to_numpy() != 0)
                pre = (dfx["rel"].to_numpy() >= -12) & (dfx["rel"].to_numpy() <= -1)
                post = (dfx["rel"].to_numpy() >= 1) & (dfx["rel"].to_numpy() <= 12)
                m_tpre = sel & pre & trat_mask; m_tpost = sel & post & trat_mask
                m_cpre = sel & pre & comp_mask; m_cpost = sel & post & comp_mask

                # ---------- distância e tempo ----------
                for desf, col, is_log in [("dist_log1p", "dist", True), ("dist_km", "dist", False),
                                         ("tempo_dias", "dias", False), ("tempo_log1p", "dias", True)]:
                    if col == "dias":
                        vals = dfx[col].to_numpy(dtype=float)
                    else:
                        vals = dfx[col].to_numpy(dtype=float)
                    # arrays por grupo, removendo NaN
                    a_tpre = vals[m_tpre]; a_tpre = a_tpre[~np.isnan(a_tpre)]
                    a_tpost = vals[m_tpost]; a_tpost = a_tpost[~np.isnan(a_tpost)]
                    a_cpre = vals[m_cpre]; a_cpre = a_cpre[~np.isnan(a_cpre)]
                    a_cpost = vals[m_cpost]; a_cpost = a_cpost[~np.isnan(a_cpost)]
                    y_t = lambda v: np.log1p(v) if is_log else v
                    d_tpre, d_tpost, d_cpre, d_cpost = y_t(a_tpre), y_t(a_tpost), y_t(a_cpre), y_t(a_cpost)
                    p_mw, rb = mwu(a_tpost, a_tpre)
                    rng = np.random.default_rng(SEED + (zlib.crc32(f'{idp}|{nivel}|{coorte}|{desf}'.encode()) % 10_000_000))
                    ic_a = ic(boot_median(d_tpost, rng) - boot_median(d_tpre, rng))
                    ic_b = ic(boot_median(d_tpost, rng) - boot_median(d_cpost, rng))
                    ic_c = ic((boot_median(d_tpost, rng) - boot_median(d_tpre, rng))
                              - (boot_median(d_cpost, rng) - boot_median(d_cpre, rng)))
                    did_med = (np.median(d_tpost) - np.median(d_tpre)) - (np.median(d_cpost) - np.median(d_cpre)) if len(d_tpost) and len(d_tpre) and len(d_cpost) and len(d_cpre) else np.nan
                    dt_pre, dt_post = desc(d_tpre), desc(d_tpost)
                    dc_pre, dc_post = desc(d_cpre), desc(d_cpost)
                    pvp_rows.append({
                        "id_projeto_persus": idp, "nivel": nivel, "coorte": coorte, "desfecho": desf,
                        "trat_pre_n": dt_pre["n"], "trat_pre_mediana": dt_pre["mediana"], "trat_pre_q1": dt_pre["q1"],
                        "trat_pre_q3": dt_pre["q3"], "trat_pre_media": dt_pre["media"], "trat_pre_p90": dt_pre["p90"],
                        "trat_post_n": dt_post["n"], "trat_post_mediana": dt_post["mediana"], "trat_post_q1": dt_post["q1"],
                        "trat_post_q3": dt_post["q3"], "trat_post_media": dt_post["media"], "trat_post_p90": dt_post["p90"],
                        "comp_pre_n": dc_pre["n"], "comp_pre_mediana": dc_pre["mediana"], "comp_pre_media": dc_pre["media"], "comp_pre_p90": dc_pre["p90"],
                        "comp_post_n": dc_post["n"], "comp_post_mediana": dc_post["mediana"], "comp_post_media": dc_post["media"], "comp_post_p90": dc_post["p90"],
                        "mwu_p_trat_post_vs_pre": p_mw, "rank_biserial": rb,
                        "boot_ic95_dif_mediana_trat_post_pre_low": ic_a[0], "boot_ic95_dif_mediana_trat_post_pre_high": ic_a[1],
                        "boot_ic95_dif_mediana_post_trat_vs_comp_low": ic_b[0], "boot_ic95_dif_mediana_post_trat_vs_comp_high": ic_b[1],
                        "did_medianas": did_med,
                        "boot_ic95_did_medianas_low": ic_c[0], "boot_ic95_did_medianas_high": ic_c[1],
                        "unidade": "log1p" if is_log else ("km" if col == "dist" else "dias"),
                    })
                    # OLS DiD
                    y = np.concatenate([d_tpost, d_tpre, d_cpost, d_cpre])
                    tr = np.concatenate([np.ones(len(d_tpost) + len(d_tpre)), np.zeros(len(d_cpost) + len(d_cpre))])
                    po = np.concatenate([np.ones(len(d_tpost)), np.zeros(len(d_tpre)), np.ones(len(d_cpost)), np.zeros(len(d_cpre))])
                    fit = fit_ols_did(y, tr, po)
                    if fit.get("ok"):
                        if desf in ("dist_log1p", "tempo_log1p"):
                            eff = (math.exp(fit["beta"]) - 1) * 100
                            eff_lo = (math.exp(fit["ci_low"]) - 1) * 100; eff_hi = (math.exp(fit["ci_high"]) - 1) * 100
                            unid = "%"
                        else:
                            eff, eff_lo, eff_hi = fit["beta"], fit["ci_low"], fit["ci_high"]
                            unid = "km" if col == "dist" else "dias"
                        did_rows.append({
                            "id_projeto_persus": idp, "nivel": nivel, "coorte": coorte, "desfecho": desf,
                            "sensibilidade": "principal", "metodo": "OLS_DiD_HC3",
                            "n_trat_pre": len(d_tpre), "n_trat_post": len(d_tpost),
                            "n_comp_pre": len(d_cpre), "n_comp_post": len(d_cpost),
                            "beta": fit["beta"], "se": fit["se"], "estat": fit["t"], "p": fit["p"],
                            "beta_ci_low": fit["ci_low"], "beta_ci_high": fit["ci_high"],
                            "efeito": eff, "efeito_ci_low": eff_lo, "efeito_ci_high": eff_hi,
                            "efeito_unidade": unid,
                        })
                        # sensibilidade cluster (apenas desfechos principais)
                        if desf in ("dist_log1p", "tempo_dias"):
                            # índices na mesma ordem dos blocos y: post_t, pre_t, post_c, pre_c
                            ii = np.concatenate([
                                np.where(m_tpost)[0], np.where(m_tpre)[0],
                                np.where(m_cpost)[0], np.where(m_cpre)[0],
                            ])
                            for clabel, ccol in [
                                ("municipio_origem", "cod_municipio_origem"),
                                ("regiao_origem", "cod_regiao_origem"),
                            ]:
                                if col == "dias":
                                    keep = ~np.isnan(dfx[col].to_numpy(float)[ii])
                                    yv = dfx[col].to_numpy(float)[ii][keep]
                                    tpost_n = int((~np.isnan(vals[m_tpost])).sum())
                                    tpre_n = int((~np.isnan(vals[m_tpre])).sum())
                                    cpost_n = int((~np.isnan(vals[m_cpost])).sum())
                                    cpre_n = int((~np.isnan(vals[m_cpre])).sum())
                                    tv = np.concatenate([np.ones(tpost_n + tpre_n), np.zeros(cpost_n + cpre_n)])
                                    pv = np.concatenate([np.ones(tpost_n), np.zeros(tpre_n),
                                                         np.ones(cpost_n), np.zeros(cpre_n)])
                                    cl = dfx[ccol].to_numpy()[ii][keep]
                                else:
                                    yv, tv, pv = y, tr, po
                                    cl = dfx[ccol].to_numpy()[ii]
                                fcl = fit_ols_did(yv, tv, pv, cluster=cl)
                                if fcl.get("ok"):
                                    if desf == "dist_log1p":
                                        effc = (math.exp(fcl["beta"]) - 1) * 100
                                        elo = (math.exp(fcl["ci_low"]) - 1) * 100; ehi = (math.exp(fcl["ci_high"]) - 1) * 100
                                    else:
                                        effc, elo, ehi = fcl["beta"], fcl["ci_low"], fcl["ci_high"]
                                    cluster_rows.append({
                                        "id_projeto_persus": idp, "nivel": nivel, "coorte": coorte, "desfecho": desf,
                                        "cluster": clabel, "n": fcl["n"], "beta": fcl["beta"], "se": fcl["se"],
                                        "t": fcl["t"], "p": fcl["p"], "beta_ci_low": fcl["ci_low"],
                                        "beta_ci_high": fcl["ci_high"], "efeito": effc,
                                        "efeito_ci_low": elo, "efeito_ci_high": ehi,
                                    })

                # ---------- proporção intermunicipal / retenção (apenas coorte limpa) ----------
                if coorte == "limpa":
                    yv = dfx["intermunicipal"].to_numpy(float)
                    def prop_stats(mask):
                        v = yv[mask]
                        return {"n": int(len(v)), "k": int(v.sum()), "p": float(v.mean()) if len(v) else np.nan}
                    st_pre, st_post, sc_pre, sc_post = prop_stats(m_tpre), prop_stats(m_tpost), prop_stats(m_cpre), prop_stats(m_cpost)
                    pp = (st_post["p"] - st_pre["p"]) * 100 if st_pre["n"] and st_post["n"] else np.nan
                    # OR post vs pre tratado (Haldane-Anscombe se zero)
                    a, b_, c_, d_ = st_post["k"], st_post["n"] - st_post["k"], st_pre["k"], st_pre["n"] - st_pre["k"]
                    if min(a, b_, c_, d_) == 0:
                        a_, b2, c2, d2 = a + 0.5, b_ + 0.5, c_ + 0.5, d_ + 0.5
                    else:
                        a_, b2, c2, d2 = a, b_, c_, d_
                    orv = (a_ * d2) / (b2 * c2) if min(b2, c2) > 0 else np.nan
                    se_or = math.sqrt(1 / a_ + 1 / b2 + 1 / c2 + 1 / d2) if np.isfinite(orv) else np.nan
                    or_lo = math.exp(math.log(orv) - 1.96 * se_or) if np.isfinite(orv) else np.nan
                    or_hi = math.exp(math.log(orv) + 1.96 * se_or) if np.isfinite(orv) else np.nan
                    tab = np.array([[st_pre["k"], st_pre["n"] - st_pre["k"]], [st_post["k"], st_post["n"] - st_post["k"]]])
                    try:
                        exp = stats.contingency.expected_freq(tab)
                        if (exp < 5).any():
                            ptest = stats.fisher_exact(tab)[1]; tname = "Fisher"
                        else:
                            ptest = stats.chi2_contingency(tab, correction=False)[1]; tname = "qui-quadrado"
                    except Exception:
                        ptest = np.nan; tname = "NE"
                    pvp_rows.append({
                        "id_projeto_persus": idp, "nivel": nivel, "coorte": coorte, "desfecho": "intermunicipal",
                        "trat_pre_n": st_pre["n"], "trat_pre_mediana": st_pre["p"], "trat_pre_q1": np.nan,
                        "trat_pre_q3": np.nan, "trat_pre_media": st_pre["p"], "trat_pre_p90": np.nan,
                        "trat_post_n": st_post["n"], "trat_post_mediana": st_post["p"], "trat_post_q1": np.nan,
                        "trat_post_q3": np.nan, "trat_post_media": st_post["p"], "trat_post_p90": np.nan,
                        "comp_pre_n": sc_pre["n"], "comp_pre_mediana": sc_pre["p"], "comp_pre_media": sc_pre["p"], "comp_pre_p90": np.nan,
                        "comp_post_n": sc_post["n"], "comp_post_mediana": sc_post["p"], "comp_post_media": sc_post["p"], "comp_post_p90": np.nan,
                        "mwu_p_trat_post_vs_pre": np.nan, "rank_biserial": np.nan,
                        "boot_ic95_dif_mediana_trat_post_pre_low": np.nan, "boot_ic95_dif_mediana_trat_post_pre_high": np.nan,
                        "boot_ic95_dif_mediana_post_trat_vs_comp_low": np.nan, "boot_ic95_dif_mediana_post_trat_vs_comp_high": np.nan,
                        "did_medianas": pp, "boot_ic95_did_medianas_low": np.nan, "boot_ic95_did_medianas_high": np.nan,
                        "unidade": "prob", "orc_post_vs_pre": orv, "orc_ci_low": or_lo, "orc_ci_high": or_hi,
                        "teste_associacao": tname, "teste_p": ptest,
                    })
                    y = yv[np.concatenate([np.where(m_tpost)[0], np.where(m_tpre)[0], np.where(m_cpost)[0], np.where(m_cpre)[0]])]
                    tr = np.concatenate([np.ones(m_tpost.sum() + m_tpre.sum()), np.zeros(m_cpost.sum() + m_cpre.sum())])
                    po = np.concatenate([np.ones(m_tpost.sum()), np.zeros(m_tpre.sum()), np.ones(m_cpost.sum()), np.zeros(m_cpre.sum())])
                    fit = fit_ols_did(y, tr, po)
                    if fit.get("ok"):
                        did_rows.append({
                            "id_projeto_persus": idp, "nivel": nivel, "coorte": coorte,
                            "desfecho": "intermunicipal_pp", "sensibilidade": "principal",
                            "metodo": "OLS_DiD_HC3", "n_trat_pre": st_pre["n"], "n_trat_post": st_post["n"],
                            "n_comp_pre": sc_pre["n"], "n_comp_post": sc_post["n"],
                            "beta": fit["beta"], "se": fit["se"], "estat": fit["t"], "p": fit["p"],
                            "beta_ci_low": fit["ci_low"], "beta_ci_high": fit["ci_high"],
                            "efeito": fit["beta"] * 100, "efeito_ci_low": fit["ci_low"] * 100,
                            "efeito_ci_high": fit["ci_high"] * 100, "efeito_unidade": "p.p.",
                        })
                        # cluster para proporção
                        ii = np.concatenate([np.where(m_tpost)[0], np.where(m_tpre)[0],
                                             np.where(m_cpost)[0], np.where(m_cpre)[0]])
                        for cname in ["cod_municipio_origem", "cod_regiao_origem"]:
                            cl = dfx[cname].to_numpy()[ii]
                            fcl = fit_ols_did(y, tr, po, cluster=cl)
                            if fcl.get("ok"):
                                cluster_rows.append({
                                    "id_projeto_persus": idp, "nivel": nivel, "coorte": coorte,
                                    "desfecho": "intermunicipal_pp", "cluster": cname, "n": fcl["n"],
                                    "beta": fcl["beta"], "se": fcl["se"], "t": fcl["t"], "p": fcl["p"],
                                    "beta_ci_low": fcl["ci_low"], "beta_ci_high": fcl["ci_high"],
                                    "efeito": fcl["beta"] * 100, "efeito_ci_low": fcl["ci_low"] * 100,
                                    "efeito_ci_high": fcl["ci_high"] * 100,
                                })

                # ---------- volume: Poisson por área de origem ----------
                if coorte == "limpa" and nivel == "macro":
                    rel_arr2 = dfx["rel"].to_numpy()
                    wpre = (rel_arr2 >= -12) & (rel_arr2 <= -1)
                    wpost = (rel_arr2 >= 1) & (rel_arr2 <= 12)
                    for nivel_v, area_col, todas, popdict, trat_area in [
                        ("macro", "cod_macro_origem", todas_macros, pop_macro, Mg),
                        ("regiao", "cod_regiao_origem", todas_regs, pop_reg, Rg),
                    ]:
                        if nivel_v == "macro":
                            areas = todas
                        else:
                            # tratada + todas as regiões fora da macro do serviço
                            regs_macro = set(macro.loc[macro["Codigo Macrorregiao de Saude"] == Mg, "Codigo Regiao de Saude"])
                            areas = [a for a in todas if a not in regs_macro or a == Rg]
                        base_areas = pd.DataFrame({"area": areas})
                        base_areas["pop"] = base_areas["area"].map(popdict).astype(float)
                        cnt_pre = dfx.loc[wpre].groupby(area_col).size().rename("n_pre")
                        cnt_post = dfx.loc[wpost].groupby(area_col).size().rename("n_post")
                        base_areas = base_areas.join(cnt_pre, on="area").join(cnt_post, on="area")
                        base_areas[["n_pre", "n_post"]] = base_areas[["n_pre", "n_post"]].fillna(0)
                        base_areas["trat"] = (base_areas["area"] == trat_area).astype(int)
                        long = pd.concat([
                            base_areas.assign(pos=0, n=base_areas["n_pre"])[["area", "n", "pop", "trat", "pos"]],
                            base_areas.assign(pos=1, n=base_areas["n_post"])[["area", "n", "pop", "trat", "pos"]],
                        ], ignore_index=True)
                        fitp = fit_glm_poisson(long)
                        trow = base_areas[base_areas["trat"] == 1].iloc[0]
                        n_pre_t, n_post_t = int(trow["n_pre"]), int(trow["n_post"])
                        n_pre_c, n_post_c = int(base_areas.loc[base_areas["trat"] == 0, "n_pre"].sum()), int(base_areas.loc[base_areas["trat"] == 0, "n_post"].sum())
                        var_pct = ((n_post_t - n_pre_t) / n_pre_t * 100) if n_pre_t > 0 else np.nan
                        # IRR tratado pós vs pré (contagens agregadas da área tratada; pop constante)
                        if n_pre_t > 0 and n_post_t > 0:
                            irr_t = n_post_t / n_pre_t
                            se_ln = math.sqrt(1 / n_post_t + 1 / n_pre_t)
                            z_t = math.log(irr_t) / se_ln
                            p_t = 2 * (1 - stats.norm.cdf(abs(z_t)))
                            irr_t_lo, irr_t_hi = math.exp(math.log(irr_t) - 1.96 * se_ln), math.exp(math.log(irr_t) + 1.96 * se_ln)
                        else:
                            irr_t = irr_t_lo = irr_t_hi = z_t = p_t = np.nan
                        vol_rows.append({
                            "id_projeto_persus": idp, "nivel": nivel_v, "coorte": coorte,
                            "n_pre_trat": n_pre_t, "n_post_trat": n_post_t,
                            "n_pre_comp": n_pre_c, "n_post_comp": n_post_c,
                            "variacao_pct_trat": var_pct,
                            "irr_trat_post_pre": irr_t, "irr_trat_ci_low": irr_t_lo, "irr_trat_ci_high": irr_t_hi,
                            "z_trat": z_t, "p_trat": p_t,
                            "did_irr": fitp.get("irr", np.nan), "did_irr_ci_low": fitp.get("irr_low", np.nan),
                            "did_irr_ci_high": fitp.get("irr_high", np.nan), "did_beta": fitp.get("beta", np.nan),
                            "did_se": fitp.get("se", np.nan), "did_p": fitp.get("p", np.nan),
                            "n_areas": len(areas), "metodo": "Poisson_DiD_area_periodo_HC3_offset_pop",
                        })
                        if fitp.get("ok"):
                            fitc = fit_glm_poisson(long, cluster=True)
                            if fitc.get("ok"):
                                cluster_rows.append({
                                    "id_projeto_persus": idp, "nivel": nivel_v, "coorte": coorte,
                                    "desfecho": "volume_poisson_irr", "cluster": "area_origem",
                                    "n": fitc["n_obs"], "beta": fitc["beta"], "se": fitc["se"],
                                    "t": float("nan"), "p": fitc["p"], "beta_ci_low": fitc["ci_low"],
                                    "beta_ci_high": fitc["ci_high"], "efeito": fitc["irr"],
                                    "efeito_ci_low": fitc["irr_low"], "efeito_ci_high": fitc["irr_high"],
                                })
                    # absorbed direct (macro e região)
                    for nivel_a, area_col, trat_area in [("macro", "cod_macro_origem", Mg), ("regiao", "cod_regiao_origem", Rg)]:
                        m_area = dfx[area_col].to_numpy() == trat_area
                        m_dest = dfx["AP_CODUNI"].to_numpy() == cnes_g
                        for jan, mask in [("pre", wpre & m_area), ("post", wpost & m_area)]:
                            den = int(mask.sum()); num = int((mask & m_dest).sum())
                            abs_rows.append({
                                "id_projeto_persus": idp, "nivel": nivel_a, "janela": jan,
                                "cnes": cnes_g, "n_apac_area": den, "n_no_greenfield": num,
                                "absorcao_pct": (num / den * 100) if den else np.nan,
                            })

        # ---------- event study (coorte limpa, ambos os níveis) ----------
        rel_all = rel_meses(df["ap_cmp"], t0)
        sel_es = (rel_all >= -12) & (rel_all <= 12) & (rel_all != 0)
        dfe = df.loc[sel_es].copy()
        dfe["rel"] = rel_all[sel_es]
        months = [t for t in range(-12, 13) if t not in (-1, 0)]
        ydist = np.log1p(dfe["dist"].to_numpy(float))
        trat_all = (dfe["cod_macro_origem"].to_numpy() == Mg)
        comp_all = (dfe["cod_macro_origem"].to_numpy() != Mg)
        for nivel_es, expr, val in [("macro", "cod_macro_origem", Mg), ("regiao", "cod_regiao_origem", Rg)]:
            tr = (dfe[expr].to_numpy() == val).astype(float)
            if comp_all.sum() == 0 or tr.sum() == 0:
                continue
            keep = ~np.isnan(ydist) & (comp_all | (tr > 0))
            y = ydist[keep]; trk = tr[keep]; relk = dfe["rel"].to_numpy()[keep]
            Xs = [np.ones(len(y)), trk]
            for t in months:
                Xs.append((relk == t).astype(float))
            for t in months:
                Xs.append(((relk == t) & (trk == 1)).astype(float))
            X = np.column_stack(Xs)
            try:
                res = sm.OLS(y, X).fit(cov_type="HC3")
                k0 = 2 + len(months)
                # teste conjunto dos leads (t=-12..-2)
                lead_idx = [k0 + months.index(t) for t in range(-12, -1)]
                R = np.zeros((len(lead_idx), X.shape[1]))
                for i, j in enumerate(lead_idx):
                    R[i, j] = 1
                try:
                    wald_p = float(res.f_test(R).pvalue)
                except Exception:
                    wald_p = np.nan
                ev_rows.append({
                    "id_projeto_persus": idp, "nivel": nivel_es, "coorte": "limpa",
                    "desfecho": "dist_log1p", "t": -1, "coef": 0.0, "se": 0.0, "p": np.nan,
                    "ci_low": 0.0, "ci_high": 0.0, "referencia": True,
                    "n_trat": int(trk.sum()), "n_comp": int((1 - trk).sum()), "wald_leads_p": wald_p,
                })
                for t in months:
                    j = k0 + months.index(t)
                    ev_rows.append({
                        "id_projeto_persus": idp, "nivel": nivel_es, "coorte": "limpa",
                        "desfecho": "dist_log1p", "t": t, "coef": float(res.params[j]),
                        "se": float(res.bse[j]), "p": float(res.pvalues[j]),
                        "ci_low": float(res.conf_int()[j][0]), "ci_high": float(res.conf_int()[j][1]),
                        "referencia": False, "n_trat": int(trk.sum()), "n_comp": int((1 - trk).sum()),
                        "wald_leads_p": wald_p,
                    })
            except Exception as e:  # noqa: BLE001
                print("  event study falhou", nivel_es, e, flush=True)

        # event study volume (Poisson por área-mês; macro e região)
        for nivel_v, area_col, todas, popdict, trat_area in [
            ("macro", "cod_macro_origem", todas_macros, pop_macro, Mg),
            ("regiao", "cod_regiao_origem", todas_regs, pop_reg, Rg),
        ]:
            if nivel_v == "macro":
                areas = todas
            else:
                regs_macro = set(macro.loc[macro["Codigo Macrorregiao de Saude"] == Mg, "Codigo Regiao de Saude"])
                areas = [a for a in todas if a not in regs_macro or a == Rg]
            months_all = [t for t in range(-12, 13) if t != 0]
            # contagens por área x mês (df limpa)
            tmp = df.copy(); tmp["rel"] = rel_meses(tmp["ap_cmp"], t0)
            tmp = tmp[(tmp["rel"] >= -12) & (tmp["rel"] <= 12) & (tmp["rel"] != 0)]
            tmp = tmp[tmp[area_col].isin(areas)]
            tab = tmp.groupby([area_col, "rel"]).size().unstack(fill_value=0)
            tab = tab.reindex(index=areas, fill_value=0)
            tab = tab.reindex(columns=months_all, fill_value=0)
            long_es = []
            for a in areas:
                for t in months_all:
                    long_es.append((a, t, int(tab.loc[a, t]), popdict.get(a, np.nan),
                                    1 if a == trat_area else 0))
            le = pd.DataFrame(long_es, columns=["area", "t", "n", "pop", "trat"])
            months_d = [t for t in months_all if t != -1]
            Xc = [np.ones(len(le)), le["trat"].to_numpy(float)]
            for t in months_d:
                Xc.append((le["t"].to_numpy() == t).astype(float))
            inter_idx = {}
            for t in months_d:
                col = ((le["t"].to_numpy() == t) & (le["trat"].to_numpy() == 1)).astype(float)
                inter_idx[t] = len(Xc)
                Xc.append(col)
            X = np.column_stack(Xc)
            try:
                res = sm.GLM(le["n"].to_numpy(float), X, family=sm.families.Poisson(),
                             offset=np.log(le["pop"].clip(lower=1).to_numpy(float))).fit(cov_type="HC3")
                ev_rows.append({
                    "id_projeto_persus": idp, "nivel": nivel_v, "coorte": "limpa",
                    "desfecho": "volume_poisson_irr", "t": -1, "coef": 0.0, "se": 0.0, "p": np.nan,
                    "ci_low": 0.0, "ci_high": 0.0, "referencia": True,
                    "n_trat": int(le["trat"].sum()), "n_comp": int((1 - le["trat"]).sum()),
                    "wald_leads_p": np.nan,
                })
                for t in months_d:
                    j = inter_idx[t]
                    ev_rows.append({
                        "id_projeto_persus": idp, "nivel": nivel_v, "coorte": "limpa",
                        "desfecho": "volume_poisson_irr", "t": t, "coef": float(res.params[j]),
                        "se": float(res.bse[j]), "p": float(res.pvalues[j]),
                        "ci_low": float(res.conf_int()[j][0]), "ci_high": float(res.conf_int()[j][1]),
                        "referencia": False, "n_trat": int(le["trat"].sum()),
                        "n_comp": int((1 - le["trat"]).sum()), "wald_leads_p": np.nan,
                    })
            except Exception as e:  # noqa: BLE001
                print("  event study volume falhou", nivel_v, e, flush=True)

        # ---------- sensibilidade -24..-13 (todos os 12 têm n_pre_12m<5) ----------
        if int(g["n_pre_12m"]) < 5:
            for coorte, base_df in [("limpa", df), ("intermunicipais", df_inter)]:
                dfx = base_df.copy()
                dfx["rel"] = rel_meses(dfx["ap_cmp"], t0)
                for nivel, expr_trat, val in [("macro", "cod_macro_origem", Mg), ("regiao", "cod_regiao_origem", Rg)]:
                    sel = (dfx["rel"].to_numpy() >= -24) & (dfx["rel"].to_numpy() <= 12) & (dfx["rel"].to_numpy() != 0)
                    pre = (dfx["rel"].to_numpy() >= -24) & (dfx["rel"].to_numpy() <= -13)
                    post = (dfx["rel"].to_numpy() >= 1) & (dfx["rel"].to_numpy() <= 12)
                    trat = dfx[expr_trat].to_numpy() == val
                    comp = dfx["cod_macro_origem"].to_numpy() != Mg
                    for desf, col, is_log in [("dist_log1p", "dist", True), ("tempo_dias", "dias", False)]:
                        vals = dfx[col].to_numpy(float)
                        for mask, arrs in []:
                            pass
                        yv = vals[sel & trat]
                        # monta blocos
                        y_tpost = np.log1p(vals[sel & post & trat]) if (is_log and col == "dist") else vals[sel & post & trat]
                        y_tpre = np.log1p(vals[sel & pre & trat]) if (is_log and col == "dist") else vals[sel & pre & trat]
                        y_cpost = np.log1p(vals[sel & post & comp]) if (is_log and col == "dist") else vals[sel & post & comp]
                        y_cpre = np.log1p(vals[sel & pre & comp]) if (is_log and col == "dist") else vals[sel & pre & comp]
                        for a in (y_tpost, y_tpre, y_cpost, y_cpre):
                            pass
                        y_tpost = y_tpost[~np.isnan(y_tpost)]; y_tpre = y_tpre[~np.isnan(y_tpre)]
                        y_cpost = y_cpost[~np.isnan(y_cpost)]; y_cpre = y_cpre[~np.isnan(y_cpre)]
                        if len(y_tpre) == 0 or len(y_tpost) == 0:
                            sens_jan_rows.append({
                                "id_projeto_persus": idp, "nivel": nivel, "coorte": coorte, "desfecho": desf,
                                "janela_pre": "-24..-13", "janela_pos": "+1..+12", "status": "NE",
                                "n_trat_pre": len(y_tpre), "n_trat_post": len(y_tpost),
                            })
                            continue
                        y = np.concatenate([y_tpost, y_tpre, y_cpost, y_cpre])
                        tr = np.concatenate([np.ones(len(y_tpost) + len(y_tpre)), np.zeros(len(y_cpost) + len(y_cpre))])
                        po = np.concatenate([np.ones(len(y_tpost)), np.zeros(len(y_tpre)), np.ones(len(y_cpost)), np.zeros(len(y_cpre))])
                        fit = fit_ols_did(y, tr, po)
                        if fit.get("ok"):
                            if desf == "dist_log1p":
                                eff = (math.exp(fit["beta"]) - 1) * 100
                                elo = (math.exp(fit["ci_low"]) - 1) * 100; ehi = (math.exp(fit["ci_high"]) - 1) * 100
                                un = "%"
                            else:
                                eff, elo, ehi, un = fit["beta"], fit["ci_low"], fit["ci_high"], "dias"
                            sens_jan_rows.append({
                                "id_projeto_persus": idp, "nivel": nivel, "coorte": coorte, "desfecho": desf,
                                "janela_pre": "-24..-13", "janela_pos": "+1..+12", "status": "ok",
                                "n_trat_pre": len(y_tpre), "n_trat_post": len(y_tpost),
                                "n_comp_pre": len(y_cpre), "n_comp_post": len(y_cpost),
                                "beta": fit["beta"], "se": fit["se"], "p": fit["p"],
                                "beta_ci_low": fit["ci_low"], "beta_ci_high": fit["ci_high"],
                                "efeito": eff, "efeito_ci_low": elo, "efeito_ci_high": ehi, "efeito_unidade": un,
                            })
                    # proporção intermunicipal (limpa)
                    if coorte == "limpa":
                        yv = dfx["intermunicipal"].to_numpy(float)
                        y_tpost = yv[sel & post & trat]; y_tpre = yv[sel & pre & trat]
                        y_cpost = yv[sel & post & comp]; y_cpre = yv[sel & pre & comp]
                        if len(y_tpre) > 0 and len(y_tpost) > 0:
                            y = np.concatenate([y_tpost, y_tpre, y_cpost, y_cpre])
                            tr = np.concatenate([np.ones(len(y_tpost) + len(y_tpre)), np.zeros(len(y_cpost) + len(y_cpre))])
                            po = np.concatenate([np.ones(len(y_tpost)), np.zeros(len(y_tpre)), np.ones(len(y_cpost)), np.zeros(len(y_cpre))])
                            fit = fit_ols_did(y, tr, po)
                            if fit.get("ok"):
                                sens_jan_rows.append({
                                    "id_projeto_persus": idp, "nivel": nivel, "coorte": coorte,
                                    "desfecho": "intermunicipal_pp", "janela_pre": "-24..-13",
                                    "janela_pos": "+1..+12", "status": "ok",
                                    "n_trat_pre": len(y_tpre), "n_trat_post": len(y_tpost),
                                    "n_comp_pre": len(y_cpre), "n_comp_post": len(y_cpost),
                                    "beta": fit["beta"], "se": fit["se"], "p": fit["p"],
                                    "beta_ci_low": fit["ci_low"], "beta_ci_high": fit["ci_high"],
                                    "efeito": fit["beta"] * 100, "efeito_ci_low": fit["ci_low"] * 100,
                                    "efeito_ci_high": fit["ci_high"] * 100, "efeito_unidade": "p.p.",
                                })
                        else:
                            sens_jan_rows.append({
                                "id_projeto_persus": idp, "nivel": nivel, "coorte": coorte,
                                "desfecho": "intermunicipal_pp", "janela_pre": "-24..-13",
                                "janela_pos": "+1..+12", "status": "NE",
                                "n_trat_pre": len(y_tpre), "n_trat_post": len(y_tpost),
                            })

        print(f"  {idp} concluído em {time.time()-t_g:.1f}s", flush=True)

    def salvar(rows: list[dict], nome: str) -> None:
        df_out = pd.DataFrame(rows)
        df_out.to_csv(out / nome, index=False, encoding="utf-8-sig")
        print(f"  {nome}: {len(df_out)} linhas", flush=True)

    salvar(pvp_rows, "pre_vs_pos.csv")
    salvar(did_rows, "did_resultados.csv")
    salvar(cluster_rows, "sensibilidade_clusters.csv")
    salvar(vol_rows, "volume_poisson.csv")
    salvar(abs_rows, "absorcao_direta.csv")
    salvar(ev_rows, "event_study_mensal.csv")
    salvar(sens_jan_rows, "sensibilidade_janela_24_13.csv")

    # sensibilidade de sobreposição: nenhum dos 12 tem sobreposição
    sobr = green[["id_projeto_persus", "comp_zero_t0", "flag_sobreposicao_macro", "flag_sobreposicao_municipio"]].copy()
    sobr["sobreposicao"] = ((sobr["flag_sobreposicao_macro"] == "Sim") | (sobr["flag_sobreposicao_municipio"] == "Sim"))
    sobr.to_csv(out / "sensibilidade_sobreposicoes.csv", index=False, encoding="utf-8-sig")
    # sensibilidade intermunicipal = subconjunto de did_resultados
    did_all = pd.DataFrame(did_rows)
    if len(did_all):
        did_all[did_all["coorte"] == "intermunicipais"].to_csv(
            out / "sensibilidade_intermunicipais.csv", index=False, encoding="utf-8-sig")

    # QC
    linhas = [
        "# QC estatístico — Etapa 6",
        "",
        f"- Semente: {SEED}; bootstrap de medianas: {B} réplicas (estatística de ordem, k ~ Binomial(n, 0.5)).",
        "- Janelas principais: pré t0-12..t0-1; pós t0+1..t0+12; t0 excluído das estimações.",
        "- Comparador: nível macro = todas as demais macrorregiões; nível região = todas as macrorregiões fora da macro do serviço.",
        "- Volume: Poisson por área de origem × período (12 meses), offset log(população IBGE 2022); HC3 principal e cluster por área na sensibilidade.",
        "- Tempo diagnóstico→RT: AR_DTINTR − AR_DTIDEN; excluídos apenas deste indicador dados ausentes, datas futuras, inversão ou >1825 dias. Sem Lei dos 60 dias.",
        "- Coorte intermunicipal: para proporção de deslocamento o desfecho é constante (todos = 1); a proporção/DiD é calculada apenas na coorte limpa.",
        "- Event study de distância: OLS log1p(km) com dummies de mês e interações tratado×mês (referência t=-1; t=0 fora); teste conjunto dos leads t=-12..-2. Event study de volume: Poisson área-mês com offset populacional.",
        "- n_pre do serviço = 0 em todos os 12 elegíveis; a sensibilidade -24..-13 foi rodada em nível de área de origem (residentes). Absorção direta do serviço na janela -24..-13 é NE (numerador pré = 0).",
        "",
        f"- linhas pre_vs_pos: {len(pvp_rows)}",
        f"- linhas did_resultados: {len(did_rows)}",
        f"- linhas sensibilidade_clusters: {len(cluster_rows)}",
        f"- linhas volume_poisson: {len(vol_rows)}",
        f"- linhas absorcao_direta: {len(abs_rows)}",
        f"- linhas event_study_mensal: {len(ev_rows)}",
        f"- linhas sensibilidade_janela_24_13: {len(sens_jan_rows)}",
        "",
        f"- tempo total: {time.time()-t_start:.1f}s",
    ]
    (out / "qc_estatistico.md").write_text("\n".join(linhas), encoding="utf-8")
    con.close()
    print("concluído", time.time() - t_start, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
