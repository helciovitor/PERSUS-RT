"""Entregáveis da Etapa 7: figuras 300 dpi, manuscrito Markdown e painel HTML."""
from __future__ import annotations

import base64
import io
import json
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.offline as po
import plotly.io as pio
from plotly.subplots import make_subplots

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "06_entregaveis"
FIG = OUT / "figuras"
FIG.mkdir(parents=True, exist_ok=True)
STAT = ROOT / "05_estatistica"


def fmt(v, d=1):
    try:
        if pd.isna(v):
            return "NE"
        return f"{float(v):,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return "NE"


def rel_meses(ap, t0):
    y = ap.str[:4].astype(int).to_numpy(); m = ap.str[4:6].astype(int).to_numpy()
    return y * 12 + m - (int(t0[:4]) * 12 + int(t0[4:6]))


def fmt_p(p):
    try:
        if pd.isna(p):
            return "NE"
        if p < 0.001:
            return "<0,001"
        return f"{p:.3f}".replace(".", ",")
    except Exception:
        return "NE"


def gerar_figuras_servico(green: pd.DataFrame, limpa: pd.DataFrame) -> pd.DataFrame:
    series_rows = []
    for _, g in green.iterrows():
        idp = g["id_projeto_persus"]; t0 = g["comp_zero_t0"]
        Mg = g["cod_macrorregiao_saude"]
        rel = rel_meses(limpa["ap_cmp"], t0)
        sub = limpa.loc[(rel >= -12) & (rel <= 12)].copy()
        sub["rel"] = rel[(rel >= -12) & (rel <= 12)]
        trat = sub["cod_macro_origem"].to_numpy() == Mg
        comp = ~trat
        months = list(range(-12, 13))
        med_t, med_c, pim_t, pim_c = [], [], [], []
        for t in months:
            m = sub["rel"].to_numpy() == t
            vt = sub.loc[m & trat, "dist_haversine_km"].dropna()
            vc = sub.loc[m & comp, "dist_haversine_km"].dropna()
            med_t.append(vt.median() if len(vt) else np.nan)
            med_c.append(vc.median() if len(vc) else np.nan)
            nit = sub.loc[m & trat]
            nic = sub.loc[m & comp]
            pim_t.append(100 * (nit["tipo_fluxo"] != "Intra-municipal").mean() if len(nit) else np.nan)
            pim_c.append(100 * (nic["tipo_fluxo"] != "Intra-municipal").mean() if len(nic) else np.nan)
            series_rows.append({"id_projeto_persus": idp, "rel_mes": t, "ap_cmp": None,
                                "mediana_km_tratado": med_t[-1], "mediana_km_comparador": med_c[-1],
                                "n_tratado": len(vt), "n_comparador": len(vc),
                                "pct_intermunicipal_tratado": pim_t[-1], "pct_intermunicipal_comparador": pim_c[-1]})
        pre = sub["rel"].to_numpy() <= -1
        post = sub["rel"].to_numpy() >= 1
        dt_pre = sub.loc[pre & trat, "dist_haversine_km"]; dt_post = sub.loc[post & trat, "dist_haversine_km"]
        dc_pre = sub.loc[pre & comp, "dist_haversine_km"]; dc_post = sub.loc[post & comp, "dist_haversine_km"]
        tt_pre = sub.loc[pre & trat, "dias"].dropna(); tt_post = sub.loc[post & trat, "dias"].dropna()
        tc_pre = sub.loc[pre & comp, "dias"].dropna(); tc_post = sub.loc[post & comp, "dias"].dropna()
        fig, axs = plt.subplots(2, 2, figsize=(13, 9), dpi=300)
        ax = axs[0, 0]
        ax.plot(months, med_t, marker="o", ms=3, color="#1f4e79", label="Tratado (macrorregião)")
        ax.plot(months, med_c, marker="s", ms=3, color="#c0504d", label="Comparador (Brasil fora da macro)")
        ax.axvline(0, color="black", ls="--", lw=1)
        ax.set_xticks(range(-12, 13, 3))
        ax.set_xlabel("Meses em relação a t=0")
        ax.set_ylabel("Mediana da distância (km)")
        ax.set_title("A. Distância mensal", loc="left", fontweight="bold")
        ax.legend(fontsize=7, frameon=False)
        ax.grid(alpha=0.25)
        for a in (axs[0, 0],):
            a.tick_params(labelsize=8)
        ax = axs[0, 1]
        bp = ax.boxplot([dt_pre.dropna(), dt_post.dropna(), dc_pre.dropna(), dc_post.dropna()],
                        tick_labels=["Tratado\npré", "Tratado\npós", "Comparador\npré", "Comparador\npós"],
                        showfliers=False, widths=0.6, patch_artist=True,
                        boxprops=dict(facecolor="#dbe5f1"), medianprops=dict(color="#1f4e79", lw=2))
        ax.set_ylabel("Distância (km)")
        ax.set_title("B. Distância pré vs pós", loc="left", fontweight="bold")
        ax.grid(alpha=0.25, axis="y"); ax.tick_params(labelsize=8)
        ax = axs[1, 0]
        vals_t = [100 * (sub.loc[pre & trat, "tipo_fluxo"] != "Intra-municipal").mean(),
                  100 * (sub.loc[post & trat, "tipo_fluxo"] != "Intra-municipal").mean()]
        vals_c = [100 * (sub.loc[pre & comp, "tipo_fluxo"] != "Intra-municipal").mean(),
                  100 * (sub.loc[post & comp, "tipo_fluxo"] != "Intra-municipal").mean()]
        x = np.arange(2); w = 0.36
        ax.bar(x - w / 2, vals_t, w, label="Tratado", color="#1f4e79")
        ax.bar(x + w / 2, vals_c, w, label="Comparador", color="#c0504d")
        for i, v in enumerate(vals_t):
            ax.text(i - w / 2, v + 1, f"{v:.1f}%", ha="center", fontsize=8)
        for i, v in enumerate(vals_c):
            ax.text(i + w / 2, v + 1, f"{v:.1f}%", ha="center", fontsize=8)
        ax.set_xticks(x); ax.set_xticklabels(["Pré", "Pós"])
        ax.set_ylabel("Deslocamento intermunicipal (%)")
        ax.set_ylim(0, 100)
        ax.set_title("C. Deslocamento intermunicipal", loc="left", fontweight="bold")
        ax.legend(fontsize=7, frameon=False); ax.grid(alpha=0.25, axis="y"); ax.tick_params(labelsize=8)
        ax = axs[1, 1]
        ax.boxplot([tt_pre, tt_post, tc_pre, tc_post],
                   tick_labels=["Tratado\npré", "Tratado\npós", "Comparador\npré", "Comparador\npós"],
                   showfliers=False, widths=0.6, patch_artist=True,
                   boxprops=dict(facecolor="#e2efda"), medianprops=dict(color="#385723", lw=2))
        ax.set_ylabel("Dias entre diagnóstico e início do tratamento")
        ax.set_title("D. Tempo diagnóstico→RT (sem linha de 60 dias)", loc="left", fontweight="bold")
        ax.grid(alpha=0.25, axis="y"); ax.tick_params(labelsize=8)
        fig.suptitle(f"{idp} — {g['municipio']}/{g['uf']} — t=0: {t0} — CNES {g['cnes_executor']}",
                     fontsize=11, fontweight="bold")
        fig.tight_layout(rect=[0, 0, 1, 0.96])
        fig.savefig(FIG / f"painel_{idp}.png", dpi=300)
        plt.close(fig)
    return pd.DataFrame(series_rows)


def gerar_forest(did: pd.DataFrame, green: pd.DataFrame) -> None:
    d = did[(did["desfecho"] == "dist_log1p") & (did["coorte"] == "limpa") & (did["sensibilidade"] == "principal")].copy()
    fig, axes = plt.subplots(1, 2, figsize=(14, 7), dpi=300, sharey=True)
    labels = {r["id_projeto_persus"]: f"{r['id_projeto_persus']} — {r['municipio']}/{r['uf']}" for _, r in green.iterrows()}
    for ax, nivel in zip(axes, ["macro", "regiao"]):
        dn = d[d["nivel"] == nivel].copy()
        dn = dn.sort_values("efeito")
        y = np.arange(len(dn))
        ax.errorbar(dn["efeito"], y, xerr=[dn["efeito"] - dn["efeito_ci_low"], dn["efeito_ci_high"] - dn["efeito"]],
                    fmt="o", color="#1f4e79", ecolor="#1f4e79", capsize=3, ms=5)
        ax.axvline(0, color="black", ls="--", lw=1)
        ax.set_yticks(y); ax.set_yticklabels([labels.get(i, i) for i in dn["id_projeto_persus"]], fontsize=8)
        ax.set_xlabel("DiD em log1p(km) → variação percentual (IC95%)")
        ax.set_title(f"{'Macrorregião' if nivel == 'macro' else 'Região de saúde'} — coorte limpa", fontweight="bold", fontsize=10)
        ax.grid(alpha=0.25, axis="x")
    fig.suptitle("Forest plot — DiD da distância (log1p km): efeito da implantação", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(FIG / "forest_plot_did_log1p.png", dpi=300)
    plt.close(fig)


def perfis_servicos(green: pd.DataFrame) -> pd.DataFrame:
    """Grupos de oferta prévia de RT na macrorregião (janela t0-12..t0-1).

    O grupo é definido pela existência de estabelecimento com APAC de RT faturada
    dentro da macrorregião do serviço (município do estabelecimento executante),
    excluindo o próprio CNES executor, na janela -12..-1. Não usa o endereço de
    residência do paciente nem o volume de APACs por residência.
    """
    import duckdb
    con = duckdb.connect()
    v4 = pd.read_csv(ROOT / "persus1_projetos_pesquisa_v4_macro.csv", dtype=str, keep_default_na=False).set_index("id_projeto_persus")
    pop = pd.read_parquet(ROOT / "03_territorio_geo" / "municipios_geo.parquet")
    pop["populacao_ibge_2022"] = pd.to_numeric(pop["populacao_ibge_2022"], errors="coerce")
    pop["cod_macrorregiao_saude"] = pop["cod_macrorregiao_saude"].astype(str)
    pop_macro = {str(k): float(v) for k, v in pop.groupby("cod_macrorregiao_saude")["populacao_ibge_2022"].sum().items()}
    rows = []
    limpa = (ROOT / "04_base_geocodificada" / "limpa.parquet").as_posix()
    for _, g in green.iterrows():
        idp = g["id_projeto_persus"]
        t0 = g["comp_zero_t0"]; Mg = str(g["cod_macrorregiao_saude"]); Rg = str(g["cod_regiao_saude"])
        cnes = g["cnes_executor"].zfill(7)
        ibge = str(v4.loc[idp, "ibge_mun6"])
        pre = [add_months_local(t0, k) for k in range(-12, 0)]
        tpre = "'" + "','".join(pre) + "'"

        def oferta(col: str, val: str) -> tuple[int, int]:
            a, b = con.execute(f"""
                SELECT count(DISTINCT AP_CODUNI), count(*) FROM read_parquet('{limpa}')
                WHERE ap_cmp IN ({tpre}) AND {col} = '{val}' AND AP_CODUNI <> '{cnes}'
            """).fetchone()
            return int(a), int(b)

        n_mun, apac_mun = oferta("cod_municipio_destino", ibge)
        n_reg, apac_reg = oferta("cod_regiao_destino", Rg)
        n_mac, apac_mac = oferta("cod_macro_destino", Mg)
        n_pre, n_dest = con.execute(f"""
            SELECT count(*), count(DISTINCT AP_CODUNI) FROM read_parquet('{limpa}')
            WHERE ap_cmp IN ({tpre}) AND cod_macro_origem = '{Mg}'
        """).fetchone()
        rows.append({
            "id_projeto_persus": idp, "municipio": g["municipio"], "uf": g["uf"], "t0": t0,
            "com_rt_previa_macro": bool(n_mac > 0),
            "grupo_rt_previa_macro": "Com RT prévia na macrorregião" if n_mac > 0 else "Sem RT prévia na macrorregião",
            "oferta_rt_municipio_pre": n_mun, "oferta_rt_regiao_pre": n_reg, "oferta_rt_macro_pre": n_mac,
            "apac_oferta_macro_pre": apac_mac,
            "n_pre_macro_12m": int(n_pre), "n_destinos_residentes_pre": int(n_dest),
            "populacao_macro": pop_macro.get(Mg, float("nan")),
            "taxa_pre_100k_macro": 1e5 * int(n_pre) / pop_macro[Mg] if pop_macro.get(Mg) else float("nan"),
        })
    con.close()
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "06_entregaveis" / "grupos_oferta_previa_rt.csv", index=False, encoding="utf-8-sig")
    return df


def add_months_local(ym: str, delta: int) -> str:
    y, m = int(ym[:4]), int(ym[4:6])
    idx = y * 12 + (m - 1) + delta
    return f"{idx // 12:04d}{idx % 12 + 1:02d}"


def gerar_manuscrito(green, res_geral, did, vol, absd, prepos, event, limpa, perfis) -> None:
    d = did[(did["coorte"] == "limpa") & (did["sensibilidade"] == "principal")].copy()
    macro_log = d[(d["nivel"] == "macro") & (d["desfecho"] == "dist_log1p")]
    reg_log = d[(d["nivel"] == "regiao") & (d["desfecho"] == "dist_log1p")]
    macro_tempo = d[(d["nivel"] == "macro") & (d["desfecho"] == "tempo_dias")]
    macro_prop = d[(d["nivel"] == "macro") & (d["desfecho"] == "intermunicipal_pp")]
    sig_neg = int(((macro_log["p"] < 0.05) & (macro_log["efeito"] < 0)).sum())
    sig_pos = int(((macro_log["p"] < 0.05) & (macro_log["efeito"] > 0)).sum())
    volm = vol[(vol["coorte"] == "limpa") & (vol["nivel"] == "macro")]
    abm = absd[(absd["nivel"] == "macro") & (absd["janela"] == "post")]
    sem = perfis[~perfis["com_rt_previa_macro"]]; com = perfis[perfis["com_rt_previa_macro"]]
    md = macro_log.merge(perfis[["id_projeto_persus", "grupo_rt_previa_macro"]], on="id_projeto_persus", how="left")
    sem_m = md[md["grupo_rt_previa_macro"].str.startswith("Sem")]; com_m = md[md["grupo_rt_previa_macro"].str.startswith("Com")]

    linhas = []
    def L(s=""): linhas.append(s)

    L("# Impacto do PER/SUS I no acesso geográfico à radioterapia no SUS: análise quasi-experimental de serviços greenfield (2019–2026)")
    L("")
    L("## Resumo")
    L("")
    L(f"Analisamos {fmt(len(limpa),0)} APACs de radioterapia aprovadas no SUS entre julho de 2019 e outubro de 2026, com residentes das 27 UFs. "
      f"Selecionamos 12 serviços greenfield do PER/SUS I com zero APAC prévia no próprio estabelecimento, janela completa de 12 meses antes e 12 meses depois do primeiro bloco de produção recorrente (t=0) e coerência territorial. "
      f"No nível de macrorregião de saúde, o DiD em log1p(km) indicou redução estatisticamente significativa da distância em {sig_neg} de 12 serviços e aumento em {sig_pos}; na região de saúde, os resultados foram semelhantes em direção. "
      f"O volume de APACs de residentes da área tratada cresceu (IRR-DiD mediano de {fmt(volm['did_irr'].median(),2)}; {int(((volm['did_p'] < 0.05) & (volm['did_irr'] > 1)).sum())} de 12 significativos), e a absorção direta mediana no primeiro ano foi de {fmt(abm['absorcao_pct'].median(),1)}%. "
      f"Agrupando os serviços pela oferta prévia de RT na macrorregião (t0-12..t0-1), os 3 serviços sem RT prévia na macrorregião concentraram os maiores efeitos (DiD mediano de {fmt(sem_m['efeito'].median(),1)}% vs. {fmt(com_m['efeito'].median(),1)}%). "
      f"Os arquivos do SIA-AR são organizados pela UF de execução; residentes de UFs sem faturamento local próprio são captados quando tratados em outros estados.")
    L("")
    L("## 1. Introdução")
    L("")
    L("O acesso à radioterapia no SUS é marcado por desigualdades regionais de oferta, longas distâncias de deslocamento e vazios assistenciais. "
      "O Plano de Expansão da Radioterapia no SUS (PER/SUS I), instituído pela Portaria GM/MS nº 3.283/2017 no âmbito da Política Nacional de Atenção Oncológica, financiou a implantação e a ampliação de serviços de radioterapia em regiões prioritárias. "
      "Este estudo avalia se a entrada em operação de serviços greenfield (construção nova, sem acelerador linear prévio) modificou a distância percorrida, o deslocamento intermunicipal, o tempo diagnóstico→tratamento e o volume de atendimentos dos residentes das áreas assistidas.")
    L("")
    L("## 2. Metodologia")
    L("")
    L("### 2.1 Dados e coorte")
    L("- **SIA-AR/DataSUS:** APACs de radioterapia aprovadas, competências 201907–202610, todos os CID-10. Cada linha APAC foi mantida como unidade de análise; **não houve deduplicação por CNS**. ")
    L("- **Cobertura:** 4.355 arquivos AR*.dbc (201201–202610) convertidos; 3.202.740 linhas no bronze histórico e 1.132.463 APACs na coorte. O arquivo AR é organizado por competência de processamento e pela UF do estabelecimento executante; a coorte foi filtrada por AP_CMP. Como o faturamento ocorre na UF de execução, Roraima não tem arquivo AR em todo o período, Amapá existe a partir de 202512, Acre a partir de 202106 e Sergipe a partir de 202005; os residentes dessas UFs tratados em outros estados são captados normalmente, e as 27 UFs estão representadas na origem. A série termina em 202610, última competência publicada; 202611 e 202612 ainda não estavam disponíveis na data da extração.")
    L("- **Território:** `macrorregioes_municipios.csv`; códigos históricos do DF (530xxx) foram normalizados para 530010. Municípios de origem ignorados (310000/350000, 4 APACs) foram sinalizados e excluídos da base limpa.")
    L("- **Geocodificação:** CNEFE 2022 (27 UFs) agregado por CEP8 e CEP5 (mediana de latitude/longitude, n_enderecos, UF predominante; 931.499 CEP8 e 24.649 CEP5; duplicatas interestaduais mantiveram maior n_enderecos). Origem: AP_CEPPCN → CEP8 → CEP5 → sede municipal. Destino: CEP físico de radioterapia do PER/SUS validado (v4) ou CEP do CNES/ST (snapshot 202611, anteriores para 4 CNES ausentes) → CEP8/CEP5 → ficha HTML (5 CNES) → sede municipal. ")
    L("- **Distância:** Haversine em pares únicos de coordenadas (R = 6371,0088 km); `dist_haversine_km_corrigido = 1,3 ×` apenas como registro.")
    L("- **Flags e base limpa:** `flag_cep_uf_divergente`, `flag_intra_mun_gt100km`, `flag_outlier_gt2500km`, união em `flag_cep_discordante_ou_outlier`; a base limpa exclui essa união e as 4 APACs com município sem match (total excluído: 2.864; limpa = 1.129.599).")
    L("")
    L("### 2.2 Seleção greenfield")
    L("De 100 projetos da planilha v4, 41 eram C/CB em operação efetiva no SUS; após auditar APAC prévia no CNES principal e secundário (histórico 201201–201906 e 201907 até a véspera), produção recorrente (primeiro bloco com ≥2 meses consecutivos, ignorando meses isolados separados por lacuna >90 dias), janela 12+12 (t0 entre 202007 e 202510) e coerência territorial, restaram **12 serviços** — todos com zero APAC prévia no próprio CNES. A elegibilidade foi definida exclusivamente pelo estabelecimento (CNES) e pela produção assistencial; razão social ou vínculo administrativo não foram critérios de seleção.")
    L("")
    L("### 2.3 Desenho estatístico")
    L("- Para cada serviço e nível (macrorregião ou região de saúde), comparação pré (t0-12..t0-1) vs pós (t0+1..t0+12), excluindo t=0. ")
    L("- **Tratados:** APACs de residentes da macrorregião (nível macro) ou da região de saúde (nível região) do serviço. **Comparador:** APACs de residentes de todas as demais macrorregiões (fora da macro do serviço). ")
    L("- **Distância e tempo:** medianas, IIQ, média, P90; Mann-Whitney U bilateral e rank-biserial; bootstrap de 2.000 réplicas para diferenças de medianas e DiD de medianas; DiD OLS com HC3 em log1p(km), km, dias e log1p(dias), com sensibilidade de erros clusterizados por município e região de origem. ")
    L("- **Fluxos:** deslocamento intermunicipal = 1[tipo_fluxo ≠ Intra-municipal]; proporções, diferença em pontos percentuais, OR com IC95%, qui-quadrado/Fisher e DiD OLS HC3. ")
    L("- **Volume:** contagem de APACs por área de origem em janelas de 12 meses; variação %, IRR pós/pré no tratado (teste z de Poisson) e DiD multiplicativo de Poisson por área×período com offset log(população IBGE 2022), HC3 e cluster por área. ")
    L("- **Tempo diagnóstico→RT:** AR_DTINTR − AR_DTIDEN; excluídos apenas deste indicador datas ausentes/inválidas/futuras, inversão ou >1.825 dias; não foi aplicada a Lei dos 60 dias. ")
    L("- **Event study:** OLS log1p(km) mensal com dummies de mês e interações tratado×mês (referência t=-1; t=0 fora), teste conjunto dos leads; Poisson área-mês para volume. Semente fixa: 20261231. ")
    L("- **Grupos de oferta prévia:** dois grupos, conforme existisse estabelecimento com APAC de RT faturada dentro da macrorregião do serviço na janela t0-12..t0-1, excluído o CNES do próprio serviço: **com RT prévia na macrorregião** e **sem RT prévia na macrorregião**. A classificação usa a localização do estabelecimento executante, não o endereço de residência do paciente. ")
    L("")
    L("## 3. Resultados")
    L("")
    L("### 3.1 Perfil da coorte")
    rg = res_geral[res_geral["base"] == "limpa"].iloc[0]
    L(f"A base limpa tem {fmt(rg['n'],0)} APACs; mediana da distância de {fmt(rg['dist_mediana'],1)} km (IIQ {fmt(rg['dist_p25'],1)}–{fmt(rg['dist_p75'],1)}), média {fmt(rg['dist_media'],1)} km, P90 {fmt(rg['dist_p90'],1)} km e máximo {fmt(limpa['dist_haversine_km'].max(),1)} km. "
      f"{fmt(rg['pct_intra_municipal'],1)}% dos tratamentos foram intra-municipais e {fmt(rg['pct_intermunicipal'],1)}% intermunicipais. A mediana do tempo diagnóstico→RT foi {fmt(rg['tempo_mediana_dias'],1)} dias (P90 {fmt(rg['tempo_p90_dias'],1)}) na base limpa. ")
    L("")
    L("### 3.2 Serviços greenfield")
    L("| ID | Município/UF | CNES | Licença/inauguração | t=0 | n pós 12m | Grupo |")
    L("|---|---|---|---|---:|---:|---|")
    pg = perfis.set_index("id_projeto_persus")
    for _, r in green.iterrows():
        gr = pg.loc[r["id_projeto_persus"], "grupo_rt_previa_macro"]
        L(f"| {r['id_projeto_persus']} | {r['municipio']}/{r['uf']} | {r['cnes_executor']} | {r['dt_licenca_ou_inauguracao']} | {r['comp_zero_t0']} | {r['n_pos_12m']} | {gr} |")
    L("")
    L("### 3.3 Distância")
    L("| ID | Nível | Efeito DiD (%) | IC95% | p | n trat pré/pós |")
    L("|---|---|---:|---|---:|---|")
    for _, r in pd.concat([macro_log, reg_log]).iterrows():
        L(f"| {r['id_projeto_persus']} | {r['nivel']} | {fmt(r['efeito'],1)} | {fmt(r['efeito_ci_low'],1)} a {fmt(r['efeito_ci_high'],1)} | {fmt_p(r['p'])} | {int(r['n_trat_pre'])}/{int(r['n_trat_post'])} |")
    L("")
    L(f"Na macrorregião, a mediana do efeito DiD em log1p(km) foi {fmt(macro_log['efeito'].median(),1)}% (variação de {fmt(macro_log['efeito'].min(),1)}% a {fmt(macro_log['efeito'].max(),1)}%). "
      f"Na região de saúde, a mediana foi {fmt(reg_log['efeito'].median(),1)}%. Os resultados por serviço e os IC95% bootstrap/Mann-Whitney estão em `05_estatistica/pre_vs_pos.csv`. ")
    L("")
    L("### 3.4 Fluxos intermunicipais e retenção local")
    L("| ID | Efeito DiD (p.p.) | IC95% | p | % intermunicipal trat pré→pós |")
    L("|---|---:|---|---:|---|")
    for _, r in macro_prop.iterrows():
        pv = prepos[(prepos["id_projeto_persus"] == r["id_projeto_persus"]) & (prepos["nivel"] == "macro") & (prepos["desfecho"] == "intermunicipal")]
        p0 = pv["trat_pre_media"].iloc[0] * 100 if len(pv) else np.nan
        p1 = pv["trat_post_media"].iloc[0] * 100 if len(pv) else np.nan
        L(f"| {r['id_projeto_persus']} | {fmt(r['efeito'],1)} | {fmt(r['efeito_ci_low'],1)} a {fmt(r['efeito_ci_high'],1)} | {fmt_p(r['p'])} | {fmt(p0,1)} → {fmt(p1,1)} |")
    L("")
    L("### 3.5 Volume e absorção direta")
    L("| ID | Nível | N pré | N pós | Variação % | IRR pós/pré tratado (IC95%) | IRR-DiD Poisson (IC95%) | p DiD |")
    L("|---|---|---:|---:|---:|---|---|---:|")
    vv = vol[(vol["coorte"] == "limpa")]
    for _, r in vv.iterrows():
        L(f"| {r['id_projeto_persus']} | {r['nivel']} | {int(r['n_pre_trat'])} | {int(r['n_post_trat'])} | {fmt(r['variacao_pct_trat'],1)} | {fmt(r['irr_trat_post_pre'],3)} ({fmt(r['irr_trat_ci_low'],3)}–{fmt(r['irr_trat_ci_high'],3)}) | {fmt(r['did_irr'],3)} ({fmt(r['did_irr_ci_low'],3)}–{fmt(r['did_irr_ci_high'],3)}) | {fmt_p(r['did_p'])} |")
    L("")
    L("**Absorção direta (macrorregião):**")
    L("| ID | Absorção pós (%) | N no greenfield / N da área |")
    L("|---|---:|---|")
    ab = absd[(absd["nivel"] == "macro") & (absd["janela"] == "post")]
    for _, r in ab.iterrows():
        L(f"| {r['id_projeto_persus']} | {fmt(r['absorcao_pct'],1)} | {int(r['n_no_greenfield'])}/{int(r['n_apac_area'])} |")
    L("")
    L("### 3.6 Tempo diagnóstico→RT e event study")
    L("| ID | Efeito DiD (dias) | IC95% | p |")
    L("|---|---:|---|---:|")
    for _, r in macro_tempo.iterrows():
        L(f"| {r['id_projeto_persus']} | {fmt(r['efeito'],1)} | {fmt(r['efeito_ci_low'],1)} a {fmt(r['efeito_ci_high'],1)} | {fmt_p(r['p'])} |")
    L("")
    evd = event[(event["desfecho"] == "dist_log1p")].groupby(["id_projeto_persus", "nivel"])["wald_leads_p"].first().reset_index()
    L(f"O teste conjunto dos leads do event study de distância (t=-12..-2) não rejeitou tendências paralelas (p≥0,05) em {int((evd['wald_leads_p'] >= 0.05).sum())} de {len(evd)} combinações serviço×nível; os coeficientes mensais estão em `05_estatistica/event_study_mensal.csv`. ")
    L("")
    L("### 3.7 Sensibilidades")
    L(f"- **Clusters:** {len(pd.read_csv(STAT / 'sensibilidade_clusters.csv'))} estimativas com erros clusterizados por município/região/área estão em `sensibilidade_clusters.csv`; a significância dos principais efeitos foi comparada com HC3. ")
    L("- **Sobreposição:** nenhum dos 12 serviços tem janela sobreposta na mesma macrorregião ou município (`sensibilidade_sobreposicoes.csv`). ")
    L("- **Coorte intermunicipal:** resultados replicados em `sensibilidade_intermunicipais.csv`; a proporção intermunicipal não é estimada nessa subcoorte por ser constante. ")
    L("")
    L("## 4. Discussão: oferta prévia de RT na macrorregião")
    L("")
    L("Os 12 serviços foram separados em dois grupos pela existência de estabelecimento com APAC de RT faturada dentro da macrorregião na janela t0-12..t0-1, excluído o próprio serviço. A medida é de oferta e não depende do endereço de residência registrado. `06_entregaveis/grupos_oferta_previa_rt.csv`.")
    L("")
    L("| ID | Município/UF | Grupo | Estabelecimentos com RT na macro (pré) | No município (pré) | N pré macro (residentes) |")
    L("|---|---|---|---:|---:|---:|")
    for _, r in perfis.iterrows():
        L(f"| {r['id_projeto_persus']} | {r['municipio']}/{r['uf']} | {r['grupo_rt_previa_macro']} | {int(r['oferta_rt_macro_pre'])} | {int(r['oferta_rt_municipio_pre'])} | {int(r['n_pre_macro_12m'])} |")
    L("")
    L("### 4.1 Sem RT prévia na macrorregião")
    L(f"Três serviços (C24, C31 e C40) não tinham nenhum estabelecimento com RT na macrorregião no pré. Nesse grupo, a mediana do DiD de distância foi {fmt(sem_m['efeito'].median(),1)}% (todos significativos), o volume teve IRR-DiD mediano de {fmt(vol[vol['id_projeto_persus'].isin(sem['id_projeto_persus']) & (vol['nivel']=='macro')]['did_irr'].median(),2)} e a absorção direta mediana foi de {fmt(ab[ab['id_projeto_persus'].isin(sem['id_projeto_persus'])]['absorcao_pct'].median(),1)}%. "
      "Nesses locais, o novo serviço é a primeira oferta de RT na macrorregião; os efeitos grandes são compatíveis com substituição de deslocamentos longos por atendimento local.")
    L("")
    L("### 4.2 Com RT prévia na macrorregião")
    L(f"Nove serviços já tinham RT na macrorregião. A mediana do DiD de distância foi {fmt(com_m['efeito'].median(),1)}%; quatro tinham RT no próprio município (C22, C33, C41, C45) e cinco não tinham RT local, mas havia oferta em outro município da macro (C21, C35, C36, C38, C43). "
      "Nesse grupo, os efeitos são mais heterogêneos e, em média, menores, como esperado quando a oferta prévia já era maior; volume e absorção ainda podem crescer pela oferta adicional.")
    L("")
    L("## 5. Limitações")
    L("- **Cobertura SIA-AR:** os arquivos são organizados pela UF de execução; Roraima não tem faturamento local em todo o período, Amapá só a partir de 202512, Acre a partir de 202106 e Sergipe a partir de 202005. Residentes dessas UFs tratados em outros estados são captados, mas o volume atribuído à residência pode ser menor do que o acesso efetivo.")
    L("- **Endereço de residência:** APACs são cadastradas com o endereço informado; parte dos pacientes pode ser registrada em outra região. Isso afeta os desfechos por residência (distância, fluxo, volume por área) e não é corrigido pela classificação por oferta.")
    L("- **Potência e pré-período:** todos os serviços têm n_pre=0 no próprio CNES; as estimativas de distância/tempo no pré vêm dos residentes da área atendidos em outros serviços, não do serviço greenfield. O DiD de volume usa áreas de origem e offset populacional, mas não controla oferta de outros serviços nem demanda reprimida. O grupo sem RT prévia na macro tem apenas 3 serviços; comparações entre grupos são descritivas.")
    L("- **Geocodificação:** CEP de origem é aproximado por CEP8/CEP5/sede; 5 CNES de destino usaram sede municipal; o CEP físico de RT do PER/SUS foi preservado quando validado. Não há coordenada do bunker/endereço exato para todos os CNES.")
    L("- **Desenho:** DiD de áreas com tratamento escalonado e janelas próprias; serviços podem gerar transbordamento para macrorregiões vizinhas. Event study de distância limitado à coorte limpa; volume mensal é ruidoso.")
    L("- **Dados:** a série termina em 202610, última competência publicada; 202611 e 202612 ainda não estavam disponíveis. Apenas C22 tem o pós até 202610. SIA não captura procedimentos não aprovados ou fora do SUS; APAC é unidade de tratamento, não de paciente.")
    L("")
    L("## 6. Conclusões")
    L("")
    L("O PER/SUS I ampliou a oferta de radioterapia em áreas selecionadas e, nos 12 serviços greenfield elegíveis, associou-se a redução da distância mediana de deslocamento e a aumento do volume de APACs de residentes das áreas tratadas, com absorção direta relevante no primeiro ano. "
      "Os efeitos foram mais intensos nos três serviços sem RT prévia na macrorregião e mais heterogêneos onde já havia oferta. "
      "O monitoramento contínuo das coortes e a qualificação do registro de residência são necessários para estimativas mais precisas.")
    L("")
    L("## Referências")
    L("- Brasil. Ministério da Saúde. Portaria de Consolidação nº 5/2017, Cap. VI, Seção II (arts. 668–678).")
    L("- Brasil. Ministério da Saúde. Portaria nº 931, de 10 de maio de 2012 (institui o Plano de Expansão da Radioterapia no SUS).")
    L("- Brasil. Ministério da Saúde. Portaria de Consolidação nº 5, de 28 de setembro de 2017 (arts. 668 a 678: Plano de Expansão da Radioterapia no SUS).")
    L("- Brasil. Ministério da Saúde. Portaria nº 3.283, de 4 de dezembro de 2017 (dispõe sobre o Plano de Expansão da Radioterapia no SUS).")
    L("- Departamento de Informática do SUS (DATASUS). SIA/SUS — Arquivos de APAC de radioterapia (AR).")
    L("- IBGE. Cadastro Nacional de Endereços para Fins Estatísticos (CNEFE), Censo Demográfico 2022; Estimativas populacionais IBGE 2022.")
    L("- Ministério da Saúde. Plano de Expansão da Radioterapia no SUS (PER/SUS I) — planilha de projetos v4 e relatórios de situação.")
    L("")
    (OUT / "manuscrito.md").write_text("\n".join(linhas), encoding="utf-8")


def gerar_painel(green, did, vol, absd, event) -> None:
    d = did[(did["coorte"] == "limpa") & (did["sensibilidade"] == "principal")].copy()
    figs = []
    # 1 forest interativo (macro)
    dm = d[(d["desfecho"] == "dist_log1p") & (d["nivel"] == "macro")].sort_values("efeito")
    f1 = go.Figure()
    f1.add_trace(go.Scatter(x=dm["efeito"], y=dm["id_projeto_persus"], mode="markers",
                            error_x=dict(type="data", symmetric=False,
                                         array=(dm["efeito_ci_high"] - dm["efeito"]),
                                         arrayminus=(dm["efeito"] - dm["efeito_ci_low"])),
                            marker=dict(size=10, color="#1f4e79"), name="DiD distância"))
    f1.add_vline(x=0, line_dash="dash", line_color="black")
    f1.update_layout(title="DiD da distância (log1p km → %) — macrorregião — coorte limpa",
                     xaxis_title="Variação percentual (IC95%)", yaxis_title="Serviço",
                     template="plotly_white", height=480)
    figs.append(("fig_forest", f1))
    # 2 absorção pós macro
    ab = absd[(absd["nivel"] == "macro") & (absd["janela"] == "post")].sort_values("absorcao_pct")
    f2 = go.Figure(go.Bar(x=ab["absorcao_pct"], y=ab["id_projeto_persus"], orientation="h",
                          marker_color="#385723",
                          text=[f"{v:.1f}%" for v in ab["absorcao_pct"]], textposition="outside"))
    f2.update_layout(title="Absorção direta no serviço greenfield — 12 meses pós — macrorregião",
                     xaxis_title="% dos residentes da área atendidos no greenfield", template="plotly_white", height=480)
    figs.append(("fig_absorcao", f2))
    # 3 volume IRR DiD
    vm = vol[vol["coorte"] == "limpa"].copy()
    f3 = make_subplots(rows=1, cols=2, subplot_titles=("Macrorregião", "Região de saúde"))
    for j, nivel in enumerate(["macro", "regiao"], start=1):
        vn = vm[vm["nivel"] == nivel].sort_values("did_irr")
        f3.add_trace(go.Scatter(x=vn["did_irr"], y=vn["id_projeto_persus"], mode="markers",
                                error_x=dict(type="data", symmetric=False,
                                             array=vn["did_irr_ci_high"] - vn["did_irr"],
                                             arrayminus=vn["did_irr"] - vn["did_irr_ci_low"]),
                                marker=dict(size=9, color="#c0504d"), showlegend=False), row=1, col=j)
        f3.add_vline(x=1, line_dash="dash", line_color="black", row=1, col=j)
    f3.update_layout(title="IRR-DiD de volume (Poisson com offset populacional; IC95%)", template="plotly_white", height=480)
    figs.append(("fig_volume", f3))
    # 4 event study macro dist log1p (12 serviços)
    ev = event[(event["desfecho"] == "dist_log1p") & (event["nivel"] == "macro") & (~event["referencia"])]
    f4 = go.Figure()
    for idp, sub in ev.groupby("id_projeto_persus"):
        sub = sub.sort_values("t")
        f4.add_trace(go.Scatter(x=sub["t"], y=sub["coef"], mode="lines+markers", name=idp, line=dict(width=1)))
    f4.add_hline(y=0, line_dash="dash", line_color="black")
    f4.add_vline(x=0, line_dash="dot", line_color="gray")
    f4.update_layout(title="Event study mensal — coefficientes tratado×mês (log1p km; ref. t=-1)",
                     xaxis_title="Meses em relação a t=0", yaxis_title="Coeficiente", template="plotly_white", height=480)
    figs.append(("fig_event", f4))

    # tabela principal did (macro limpa)
    tab = d[(d["nivel"] == "macro")].copy()
    cols = ["id_projeto_persus", "desfecho", "n_trat_pre", "n_trat_post", "efeito", "efeito_ci_low", "efeito_ci_high", "p", "efeito_unidade"]
    tab = tab[cols].sort_values(["id_projeto_persus", "desfecho"])
    html_table = tab.to_html(index=False, classes="tbl", border=0, float_format=lambda x: f"{x:.3f}" if abs(x) < 1000 else f"{x:.0f}")
    green_html = green[["id_projeto_persus", "hospital", "municipio", "uf", "cnes_executor", "dt_licenca_ou_inauguracao", "comp_zero_t0", "n_pre_12m", "n_pos_12m"]].to_html(index=False, classes="tbl", border=0)

    plot_html = []
    for i, (name, fig) in enumerate(figs):
        plot_html.append(f'<div id="{name}" class="plot"></div>')
    scripts = []
    for name, fig in figs:
        scripts.append(f"Plotly.newPlot('{name}', {fig.to_json()}['data'], {fig.to_json()}['layout'], {{responsive:true}});")

    html = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>PER/SUS I — Painel de resultados</title>
<style>
body{{font-family:Arial,Helvetica,sans-serif;margin:0;background:#f6f8fb;color:#1d2b36}}
header{{background:#1f4e79;color:#fff;padding:24px 32px}}
header h1{{margin:0 0 6px;font-size:22px}} header p{{margin:0;opacity:.9;font-size:13px}}
main{{padding:24px 32px;max-width:1400px;margin:auto}}
section{{background:#fff;border-radius:8px;padding:18px 22px;margin-bottom:18px;box-shadow:0 1px 4px rgba(0,0,0,.08)}}
h2{{color:#1f4e79;font-size:18px;margin-top:0}}
.plot{{height:500px;margin-bottom:8px}}
.tbl{{border-collapse:collapse;font-size:12px;width:100%}}
.tbl th{{background:#e8eef5;text-align:left;padding:6px;position:sticky;top:0}}
.tbl td{{border-bottom:1px solid #e5e5e5;padding:5px 6px}}
.scroll{{max-height:430px;overflow:auto}}
.kpi{{display:flex;gap:14px;flex-wrap:wrap}}
.kpi div{{flex:1;min-width:150px;background:#eef3f9;border-radius:8px;padding:12px}}
.kpi b{{display:block;font-size:22px;color:#1f4e79}}
.note{{font-size:12px;color:#4a5a68;line-height:1.45}}
a{{color:#1f4e79}}
</style></head><body>
<header><h1>PER/SUS I e acesso geográfico à radioterapia no SUS</h1>
<p>Painel interativo offline — coorte 201907–202610; 12 serviços greenfield; base limpa; semente 20261231</p></header>
<main>
<section><h2>Leitura rápida</h2>
<div class="kpi">
<div><b>1.129.599</b>APACs na base limpa</div>
<div><b>12</b>serviços greenfield elegíveis</div>
<div><b>12/12</b>com zero APAC prévia no CNES</div>
<div><b>20,90 km</b>mediana global da distância</div>
<div><b>{fmt((d[(d['nivel']=='macro') & (d['desfecho']=='dist_log1p')]['efeito']).median(),1)}%</b>mediana do DiD log1p(km), macrorregião</div>
</div>
<p class="note">Tratados = residentes da macrorregião/região do serviço; comparador = residentes das demais macrorregiões. Janelas pré t0-12..t0-1 e pós t0+1..t0+12; t=0 excluído das estimações. Sem linha da Lei dos 60 dias. Faturamento pela UF de execução; 27 UFs representadas na residência.</p>
</section>
<section><h2>Serviços greenfield elegíveis (Gate B)</h2><div class="scroll">{green_html}</div></section>
<section><h2>Distância — DiD log1p(km)</h2>{plot_html[0]}</section>
<section><h2>Absorção direta</h2>{plot_html[1]}</section>
<section><h2>Volume — IRR-DiD de Poisson</h2>{plot_html[2]}</section>
<section><h2>Event study mensal — distância</h2>{plot_html[3]}</section>
<section><h2>Tabela de resultados DiD — macrorregião, coorte limpa</h2><div class="scroll">{html_table}</div></section>
<section><h2>Arquivos e métodos</h2><p class="note">
Dados detalhados: <code>05_estatistica/</code> (pre_vs_pos.csv, did_resultados.csv, volume_poisson.csv, absorcao_direta.csv, event_study_mensal.csv, sensibilidade_*.csv, resumo_*.csv).<br>
Figuras 300 dpi: <code>06_entregaveis/figuras/</code> (painéis A–D por serviço e forest plot).<br>
Manuscrito: <code>06_entregaveis/manuscrito.md</code>. Auditoria greenfield: <code>02_greenfield/auditoria_greenfield.md</code>.<br>
Métodos: distância Haversine (R=6371,0088 km) em pares únicos; CNEFE 2022 por CEP8/CEP5; CEP de RT do PER/SUS priorizado; base limpa exclui flag_cep_discordante_ou_outlier e 4 APACs de município ignorado; bootstrap de medianas com 2.000 réplicas; erros HC3 e clusterizados.
</p></section>
</main>
<script>{po.get_plotlyjs()}</script>
<script>{''.join(scripts)}</script>
</body></html>"""
    (OUT / "painel_interativo.html").write_text(html, encoding="utf-8")


def main() -> int:
    green = pd.read_csv(ROOT / "02_greenfield" / "servicos_greenfield_elegiveis.csv", dtype=str, keep_default_na=False)
    limpa = pd.read_parquet(ROOT / "04_base_geocodificada" / "limpa.parquet",
                            columns=["ap_cmp", "cod_macro_origem", "cod_regiao_origem", "tipo_fluxo",
                                     "dist_haversine_km", "AR_DTIDEN", "AR_DTINTR"])
    limpa["ap_cmp"] = limpa["ap_cmp"].astype(str)
    di = pd.to_datetime(limpa["AR_DTIDEN"], format="%Y%m%d", errors="coerce")
    dt = pd.to_datetime(limpa["AR_DTINTR"], format="%Y%m%d", errors="coerce")
    dias = (dt - di).dt.days
    limpa["dias"] = dias.where((dias >= 0) & (dias <= 1825) & (di >= pd.Timestamp("2000-01-01")) & (dt <= pd.Timestamp("2026-12-31")))

    res_geral = pd.read_csv(STAT / "resumo_geral.csv")
    did = pd.read_csv(STAT / "did_resultados.csv")
    vol = pd.read_csv(STAT / "volume_poisson.csv")
    absd = pd.read_csv(STAT / "absorcao_direta.csv")
    prepos = pd.read_csv(STAT / "pre_vs_pos.csv")
    event = pd.read_csv(STAT / "event_study_mensal.csv")

    print("gerando figuras por serviço...", flush=True)
    series = gerar_figuras_servico(green, limpa)
    series.to_csv(OUT / "series_mensais_servico.csv", index=False, encoding="utf-8-sig")
    print("forest plot...", flush=True)
    gerar_forest(did, green)
    print("perfis estruturais...", flush=True)
    perfis = perfis_servicos(green)
    print("manuscrito...", flush=True)
    gerar_manuscrito(green, res_geral, did, vol, absd, prepos, event, limpa, perfis)
    print("painel html...", flush=True)
    gerar_painel(green, did, vol, absd, event)
    print("entregáveis concluídos", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
