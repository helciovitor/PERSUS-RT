"""Etapa 7b: análise descritiva por grupos de oferta prévia de RT na macrorregião
e figuras do artigo.

Gera:
- 05_estatistica/resumo_por_grupo_oferta.csv
- 06_entregaveis/tabela_servicos_grupos.csv
- 06_entregaveis/figuras/artigo_fig1_forest.png
- 06_entregaveis/figuras/artigo_fig2_event_study.png
- 06_entregaveis/figuras/artigo_fig3_trajetorias_sem_rt.png
- 06_entregaveis/figuras/artigo_fig4_grupos.png
- 06_entregaveis/figuras/artigo_fig5_fluxograma.png
- 05_estatistica/qc_grupos.md

A classificação dos grupos vem de 06_entregaveis/grupos_oferta_previa_rt.csv
(gerado em s11): grupo definido pela existência de estabelecimento com APAC de RT
faturada na macrorregião na janela t0-12..t0-1, excluído o CNES do serviço.
"""
from __future__ import annotations

import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
STAT = ROOT / "05_estatistica"
OUT = ROOT / "06_entregaveis"
FIG = OUT / "figuras"
FIG.mkdir(parents=True, exist_ok=True)

COR_SEM = "#B84A3A"
COR_COM = "#2E6E8E"
CINZA = "#6B7280"
NOMES = {
    "C21": "Bragança Paulista/SP", "C22": "Brasília (Taguatinga)/DF", "C24": "Itajaí/SC",
    "C31": "Rondonópolis/MT", "C33": "Santo André/SP", "C35": "Mogi Guaçu/SP",
    "C36": "Tubarão/SC", "C38": "Bagé/RS", "C40": "Joaçaba/SC", "C41": "Fortaleza/CE",
    "C43": "Jacareí/SP", "C45": "Marília/SP",
}


def carregar():
    grupos = pd.read_csv(OUT / "grupos_oferta_previa_rt.csv")
    grupos["id_projeto_persus"] = grupos["id_projeto_persus"].astype(str)
    did = pd.read_csv(STAT / "did_resultados.csv")
    did = did[(did["coorte"] == "limpa") & (did["sensibilidade"] == "principal")].copy()
    vol = pd.read_csv(STAT / "volume_poisson.csv")
    vol = vol[vol["coorte"] == "limpa"].copy()
    absd = pd.read_csv(STAT / "absorcao_direta.csv")
    prepos = pd.read_csv(STAT / "pre_vs_pos.csv")
    prepos = prepos[prepos["coorte"] == "limpa"].copy()
    event = pd.read_csv(STAT / "event_study_mensal.csv")
    event = event[(event["coorte"] == "limpa")].copy()
    return grupos, did, vol, absd, prepos, event


def montar_tabela_servicos(grupos, did, vol, absd, prepos):
    df = grupos.copy()
    for nivel, suf in [("macro", "macro"), ("regiao", "regiao")]:
        d = did[(did["nivel"] == nivel) & (did["desfecho"] == "dist_log1p")].set_index("id_projeto_persus")
        p = prepos[(prepos["nivel"] == nivel) & (prepos["desfecho"] == "dist_km")].set_index("id_projeto_persus")
        df[f"did_dist_{suf}_pct"] = df["id_projeto_persus"].map(d["efeito"])
        df[f"did_dist_{suf}_ci_low"] = df["id_projeto_persus"].map(d["efeito_ci_low"])
        df[f"did_dist_{suf}_ci_high"] = df["id_projeto_persus"].map(d["efeito_ci_high"])
        df[f"did_dist_{suf}_p"] = df["id_projeto_persus"].map(d["p"])
        df[f"dist_pre_{suf}_mediana_km"] = df["id_projeto_persus"].map(p["trat_pre_mediana"])
        df[f"dist_pos_{suf}_mediana_km"] = df["id_projeto_persus"].map(p["trat_post_mediana"])
    di = did[(did["nivel"] == "macro") & (did["desfecho"] == "intermunicipal_pp")].set_index("id_projeto_persus")
    df["did_interm_pp_macro"] = df["id_projeto_persus"].map(di["efeito"])
    df["did_interm_pp_macro_ci_low"] = df["id_projeto_persus"].map(di["efeito_ci_low"])
    df["did_interm_pp_macro_ci_high"] = df["id_projeto_persus"].map(di["efeito_ci_high"])
    df["did_interm_pp_macro_p"] = df["id_projeto_persus"].map(di["p"])
    pi = prepos[(prepos["nivel"] == "macro") & (prepos["desfecho"] == "intermunicipal")].set_index("id_projeto_persus")
    df["pct_interm_pre_macro"] = 100 * df["id_projeto_persus"].map(pi["trat_pre_media"])
    df["pct_interm_pos_macro"] = 100 * df["id_projeto_persus"].map(pi["trat_post_media"])
    v = vol[vol["nivel"] == "macro"].set_index("id_projeto_persus")
    df["volume_irr_did_macro"] = df["id_projeto_persus"].map(v["did_irr"])
    df["volume_irr_did_ci_low"] = df["id_projeto_persus"].map(v["did_irr_ci_low"])
    df["volume_irr_did_ci_high"] = df["id_projeto_persus"].map(v["did_irr_ci_high"])
    df["volume_irr_did_p"] = df["id_projeto_persus"].map(v["did_p"])
    df["volume_variacao_pct_macro"] = df["id_projeto_persus"].map(v["variacao_pct_trat"])
    a = absd[(absd["nivel"] == "macro") & (absd["janela"] == "post")].set_index("id_projeto_persus")
    df["absorcao_pct_macro"] = df["id_projeto_persus"].map(a["absorcao_pct"])
    df["absorcao_num"] = df["id_projeto_persus"].map(a["n_no_greenfield"])
    df["absorcao_den"] = df["id_projeto_persus"].map(a["n_apac_area"])
    return df


def resumo_grupos(tab, did, vol, absd, prepos):
    rows = []
    for nivel in ["macro", "regiao"]:
        for grp, sub in tab.groupby("grupo_rt_previa_macro"):
            ids = set(sub["id_projeto_persus"])
            d = did[(did["nivel"] == nivel) & (did["desfecho"] == "dist_log1p") & did["id_projeto_persus"].isin(ids)]
            v = vol[(vol["nivel"] == nivel) & vol["id_projeto_persus"].isin(ids)]
            a = absd[(absd["nivel"] == nivel) & (absd["janela"] == "post") & absd["id_projeto_persus"].isin(ids)]
            p = prepos[(prepos["nivel"] == nivel) & (prepos["desfecho"] == "dist_km") & prepos["id_projeto_persus"].isin(ids)]
            pi = prepos[(prepos["nivel"] == nivel) & (prepos["desfecho"] == "intermunicipal") & prepos["id_projeto_persus"].isin(ids)]
            rows.append({
                "nivel": nivel, "grupo": grp, "n_servicos": len(sub),
                "did_dist_mediana_pct": d["efeito"].median(),
                "did_dist_min_pct": d["efeito"].min(), "did_dist_max_pct": d["efeito"].max(),
                "did_dist_neg_sig": int(((d["p"] < 0.05) & (d["efeito"] < 0)).sum()),
                "did_dist_pos_sig": int(((d["p"] < 0.05) & (d["efeito"] > 0)).sum()),
                "did_dist_nao_sig": int((d["p"] >= 0.05).sum()),
                "volume_irr_mediana": v["did_irr"].median(),
                "volume_aumento_sig": int(((v["did_p"] < 0.05) & (v["did_irr"] > 1)).sum()),
                "absorcao_mediana_pct": a["absorcao_pct"].median(),
                "dist_pre_mediana_km": p["trat_pre_mediana"].median(),
                "dist_pos_mediana_km": p["trat_post_mediana"].median(),
                "pct_interm_pre_mediana": 100 * pi["trat_pre_media"].median(),
                "n_pre_macro_mediana": sub["n_pre_macro_12m"].median(),
            })
    return pd.DataFrame(rows)


def fig_forest(tab, did):
    d = did[did["desfecho"] == "dist_log1p"].copy()
    d["grupo"] = d["id_projeto_persus"].map(tab.set_index("id_projeto_persus")["grupo_rt_previa_macro"])
    rot = {r["id_projeto_persus"]: f"{r['id_projeto_persus']}  {NOMES.get(r['id_projeto_persus'], r['municipio'] + '/' + r['uf'])}" for _, r in tab.iterrows()}
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 5.0), dpi=300)
    for ax, nivel, titulo in zip(axes, ["macro", "regiao"], ["Macrorregião de saúde", "Região de saúde"]):
        dn = d[d["nivel"] == nivel].sort_values("efeito")
        y = np.arange(len(dn))
        for i, r in enumerate(dn.itertuples()):
            cor = COR_SEM if r.grupo.startswith("Sem") else COR_COM
            ax.plot([r.efeito_ci_low, r.efeito_ci_high], [i, i], color=cor, lw=1.6)
            ax.plot(r.efeito, i, "o", color=cor, ms=5)
        ax.axvline(0, color="black", ls="--", lw=0.9)
        ax.set_yticks(y)
        ax.set_yticklabels([rot.get(i, i) for i in dn["id_projeto_persus"]], fontsize=7)
        ax.set_title(titulo, fontsize=9.5, fontweight="bold")
        ax.set_xlabel("Variação estimada da distância (%)", fontsize=8)
        ax.tick_params(axis="x", labelsize=7.5)
        ax.grid(alpha=0.25, axis="x")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    from matplotlib.lines import Line2D
    handles = [Line2D([0], [0], marker="o", color=COR_SEM, lw=1.4, ms=5, label="Sem RT prévia na macrorregião"),
               Line2D([0], [0], marker="o", color=COR_COM, lw=1.4, ms=5, label="Com RT prévia na macrorregião")]
    axes[1].legend(handles=handles, fontsize=6.3, frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG / "artigo_fig1_forest.png", dpi=300)
    plt.close(fig)


def fig_event(event, tab):
    e = event[(event["desfecho"] == "dist_log1p") & (event["nivel"] == "macro")].copy()
    e["grupo"] = e["id_projeto_persus"].map(tab.set_index("id_projeto_persus")["grupo_rt_previa_macro"])
    ordem = tab.sort_values(["com_rt_previa_macro", "id_projeto_persus"])["id_projeto_persus"].tolist()
    fig, axes = plt.subplots(4, 3, figsize=(7.4, 8.2), dpi=300, sharex=True, sharey=True)
    ymin, ymax = -3.3, 1.6
    for ax, idp in zip(axes.flat, ordem):
        sub = e[e["id_projeto_persus"] == idp].sort_values("t")
        grp = sub["grupo"].iloc[0]
        cor = COR_SEM if grp.startswith("Sem") else COR_COM
        ax.axvspan(0.5, 12.5, color="#EEF2F6", zorder=0)
        ax.axhline(0, color="black", lw=0.6)
        ax.axvline(0, color="black", lw=0.6, ls=":")
        ax.errorbar(sub["t"], sub["coef"], yerr=[sub["coef"] - sub["ci_low"], sub["ci_high"] - sub["coef"]],
                    fmt="o", ms=2.3, lw=0.9, capsize=1.5, color=cor)
        ax.set_ylim(ymin, ymax)
        ax.set_xlim(-12.8, 12.8)
        ax.set_xticks([-12, -6, 0, 6, 12])
        ax.tick_params(labelsize=6.5)
        ax.set_title(idp, fontsize=8, fontweight="bold", color=cor, pad=2)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    for ax in axes[:, 0]:
        ax.set_ylabel("Coeficiente", fontsize=7)
    for ax in axes[-1, :]:
        ax.set_xlabel("Meses em relação ao início", fontsize=7)
    fig.tight_layout(h_pad=0.6, w_pad=0.3)
    fig.savefig(FIG / "artigo_fig2_event_study.png", dpi=300)
    plt.close(fig)


def fig_trajetorias(tab):
    limpa = pd.read_parquet(ROOT / "04_base_geocodificada" / "limpa.parquet",
                            columns=["ap_cmp", "cod_macro_origem", "dist_haversine_km"])
    limpa["ap_cmp"] = limpa["ap_cmp"].astype(str)
    green = pd.read_csv(ROOT / "02_greenfield" / "servicos_greenfield_elegiveis.csv", dtype=str, keep_default_na=False)
    macro_map = green.set_index("id_projeto_persus")["cod_macrorregiao_saude"].to_dict()
    ids = tab.loc[~tab["com_rt_previa_macro"]].sort_values("id_projeto_persus")
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.7), dpi=300)
    for ax, r in zip(axes, ids.itertuples()):
        t0 = str(r.t0)
        y0, m0 = int(t0[:4]), int(t0[4:6])
        base = y0 * 12 + m0 - 1
        ap = limpa["ap_cmp"]
        rel = ap.str[:4].astype(int).to_numpy() * 12 + ap.str[4:6].astype(int).to_numpy() - 1 - base
        mask = (rel >= -12) & (rel <= 12)
        sub = limpa.loc[mask].copy()
        sub["rel"] = rel[mask]
        sub["tratado"] = sub["cod_macro_origem"].to_numpy() == str(macro_map[r.id_projeto_persus])
        meses = list(range(-12, 13))
        med_t, med_c = [], []
        for t in meses:
            mt = sub.loc[sub["rel"] == t]
            vt = mt.loc[mt["tratado"], "dist_haversine_km"].dropna()
            vc = mt.loc[~mt["tratado"], "dist_haversine_km"].dropna()
            med_t.append(vt.median() if len(vt) else np.nan)
            med_c.append(vc.median() if len(vc) else np.nan)
        ax.plot(meses, med_t, color=COR_SEM, lw=1.6, label="Área tratada")
        ax.plot(meses, med_c, color=CINZA, lw=1.3, ls="--", label="Comparador")
        ax.axvline(0, color="black", lw=0.8, ls=":")
        ax.set_title(f"{r.id_projeto_persus} — {NOMES.get(r.id_projeto_persus, r.municipio + '/' + r.uf)}", fontsize=8, fontweight="bold")
        ax.set_xticks([-12, -6, 0, 6, 12])
        ax.tick_params(labelsize=6.5)
        ax.grid(alpha=0.2)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].set_ylabel("Mediana da distância (km)", fontsize=7)
    axes[0].legend(fontsize=6, frameon=False)
    for ax in axes:
        ax.set_xlabel("Meses em relação ao início", fontsize=7)
    fig.tight_layout(w_pad=0.8)
    fig.savefig(FIG / "artigo_fig3_trajetorias_sem_rt.png", dpi=300)
    plt.close(fig)


def fig_grupos(tab):
    df = tab.sort_values(["com_rt_previa_macro", "did_dist_macro_pct"], ascending=[False, True]).reset_index(drop=True)
    cores = [COR_SEM if not c else COR_COM for c in df["com_rt_previa_macro"]]
    y = np.arange(len(df))
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 4.3), dpi=300, sharey=True)
    ax = axes[0]
    ax.barh(y, df["did_dist_macro_pct"], color=cores, height=0.65)
    ax.axvline(0, color="black", lw=0.7)
    ax.set_xlabel("DiD da distância (%)", fontsize=7.5)
    ax.set_title("A. Distância", fontsize=8.5, fontweight="bold", loc="left")
    ax = axes[1]
    ax.barh(y, df["volume_irr_did_macro"] - 1, left=1, color=cores, height=0.65)
    ax.axvline(1, color="black", lw=0.7)
    ax.set_xlabel("Razão de volume (DiD)", fontsize=7.5)
    ax.set_title("B. Volume", fontsize=8.5, fontweight="bold", loc="left")
    ax = axes[2]
    ax.barh(y, df["absorcao_pct_macro"], color=cores, height=0.65)
    ax.set_xlabel("Absorção no 1º ano (%)", fontsize=7.5)
    ax.set_title("C. Absorção direta", fontsize=8.5, fontweight="bold", loc="left")
    ax.set_yticks(y)
    ax.set_yticklabels(df["id_projeto_persus"], fontsize=7)
    for a in axes:
        a.tick_params(axis="x", labelsize=6.5)
        a.grid(alpha=0.2, axis="x")
        for s in ("top", "right"):
            a.spines[s].set_visible(False)
    axes[1].set_xscale("log")
    axes[1].set_xticks([1, 2, 5, 10])
    axes[1].set_xticklabels(["1", "2", "5", "10"])
    axes[1].axvline(1, color="black", lw=0.7)
    fig.tight_layout(w_pad=0.6)
    fig.savefig(FIG / "artigo_fig4_grupos.png", dpi=300)
    plt.close(fig)


def fig_fluxograma():
    import textwrap
    etapas = [
        ("100 projetos da planilha do PER/SUS I", 9.0),
        ("41 serviços de construção nova em operação efetiva, auditados", 7.0),
        ("37 serviços sem APAC prévia no próprio CNES", 4.9),
        ("20 serviços com produção recorrente", 2.8),
    ]
    excl = [
        (0, "59 excluídos: 52 de outras tipologias, 4 excluídos pelo CG e 3 sem operação efetiva"),
        (1, "4 excluídos: já tinham APAC no próprio CNES"),
        (2, "17 excluídos: sem produção recorrente"),
        (3, "8 excluídos: início da produção fora da janela 2020–2025"),
    ]
    fig, ax = plt.subplots(figsize=(6.9, 6.0), dpi=300)
    ax.set_xlim(0, 10); ax.set_ylim(0.2, 10.0); ax.axis("off")
    x0, w = 0.35, 5.55
    for txt, yy in etapas:
        ax.add_patch(FancyBboxPatch((x0, yy - 0.42), w, 0.84, boxstyle="round,pad=0.02,rounding_size=0.10",
                                    linewidth=1.0, edgecolor="#1F4E79", facecolor="#EAF1F7"))
        ax.text(x0 + w / 2, yy, textwrap.fill(txt, 46), ha="center", va="center", fontsize=8.0, color="#1B2B3A")
    for i in range(len(etapas) - 1):
        ax.add_patch(FancyArrowPatch((x0 + w / 2, etapas[i][1] - 0.42), (x0 + w / 2, etapas[i + 1][1] + 0.42),
                                     arrowstyle="-|>", mutation_scale=9, color="#1F4E79", lw=1.0))
    for idx, txt in excl[:-1]:
        yy = (etapas[idx][1] + etapas[idx + 1][1]) / 2
        ax.add_patch(FancyBboxPatch((6.15, yy - 0.34), 3.55, 0.68, boxstyle="round,pad=0.02,rounding_size=0.07",
                                    linewidth=0.8, edgecolor="#B84A3A", facecolor="#FBEAE6"))
        ax.text(7.925, yy, textwrap.fill(txt, 40), ha="center", va="center", fontsize=6.3, color="#5A2318")
        ax.plot([x0 + w, 6.15], [yy, yy], color="#B84A3A", lw=0.8, ls=":")
    yf = 0.9
    ax.add_patch(FancyArrowPatch((x0 + w / 2, etapas[-1][1] - 0.42), (x0 + w / 2, yf + 0.55),
                                 arrowstyle="-|>", mutation_scale=9, color="#1F4E79", lw=1.0))
    ax.add_patch(FancyBboxPatch((0.85, yf - 0.55), 8.3, 1.1, boxstyle="round,pad=0.02,rounding_size=0.12",
                                linewidth=1.4, edgecolor="#1F4E79", facecolor="#D6E6F2"))
    ax.text(5.0, yf, "12 serviços greenfield elegíveis\n(9 com RT prévia na macrorregião; 3 sem)", ha="center", va="center",
            fontsize=8.4, fontweight="bold", color="#12324F")
    # seta de exclusão final
    yy = (etapas[-1][1] + yf + 0.55) / 2
    ax.add_patch(FancyBboxPatch((6.15, yy - 0.34), 3.55, 0.68, boxstyle="round,pad=0.02,rounding_size=0.07",
                                linewidth=0.8, edgecolor="#B84A3A", facecolor="#FBEAE6"))
    ax.text(7.925, yy, textwrap.fill("8 excluídos: início da produção fora da janela 2020–2025", 40), ha="center", va="center",
            fontsize=6.3, color="#5A2318")
    ax.plot([x0 + w, 6.15], [yy, yy], color="#B84A3A", lw=0.8, ls=":")
    fig.tight_layout()
    fig.savefig(FIG / "artigo_fig5_fluxograma.png", dpi=300)
    plt.close(fig)


def main() -> int:
    grupos, did, vol, absd, prepos, event = carregar()
    tab = montar_tabela_servicos(grupos, did, vol, absd, prepos)
    tab.to_csv(OUT / "tabela_servicos_grupos.csv", index=False, encoding="utf-8-sig")
    res = resumo_grupos(tab, did, vol, absd, prepos)
    res.to_csv(STAT / "resumo_por_grupo_oferta.csv", index=False, encoding="utf-8-sig")
    print(res.round(2).to_string(index=False))
    fig_forest(tab, did)
    fig_event(event, tab)
    fig_trajetorias(tab)
    fig_grupos(tab)
    fig_fluxograma()
    qc = [
        "# QC — grupos de oferta prévia de RT na macrorregião",
        "",
        "- Grupo definido pela existência de estabelecimento com APAC de RT faturada (município do estabelecimento executante) dentro da macrorregião do serviço na janela t0-12..t0-1, excluído o CNES do próprio serviço.",
        "- A classificação não usa endereço de residência nem volume de APACs por residência.",
        "- Grupos: 'Com RT prévia na macrorregião' (9 serviços) e 'Sem RT prévia na macrorregião' (3: C24, C31, C40).",
        "- Resultados por serviço (DiD, volume, absorção) não dependem do grupo e são idênticos aos de 05_estatistica/.",
        "- Resumo descritivo dos grupos em 05_estatistica/resumo_por_grupo_oferta.csv; tabela por serviço em 06_entregaveis/tabela_servicos_grupos.csv.",
        "- O grupo sem RT prévia tem apenas 3 serviços; comparações entre grupos são descritivas, sem teste formal de modificação de efeito.",
    ]
    (STAT / "qc_grupos.md").write_text("\n".join(qc) + "\n", encoding="utf-8")
    print("figuras e tabelas de grupo concluídas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
