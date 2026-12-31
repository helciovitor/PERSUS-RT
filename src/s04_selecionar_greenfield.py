"""Seleção dos serviços greenfield (Etapa 3 / Gate B).

Regras aprovadas:
- C/CB, não excluído CG, em operação efetiva no SUS.
- Zero APAC antes do mês de referência (licença AN SN/CNEN; se ausente, inauguração).
- t=0 = primeiro mês do primeiro bloco com >=2 meses consecutivos ativos;
  blocos separados por lacuna > 90 dias entre competências; meses isolados
  antes de lacuna > 90 dias não definem t=0.
- Janela 12+12 dentro de 201907-202610 => t0 entre 202007 e 202510.
- Não descarta n_pre=0/<5; marca NE e sensibilidade -24..-13.
"""
from __future__ import annotations

import csv
import json
import pathlib
import sys
from datetime import date
from typing import Any

import duckdb
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "intermediate" / "sia_ar.duckdb"
OUT = ROOT / "02_greenfield"
OUT.mkdir(exist_ok=True)


def add_months(ym: str, delta: int) -> str:
    y, m = int(ym[:4]), int(ym[4:6])
    idx = y * 12 + (m - 1) + delta
    return f"{idx // 12:04d}{idx % 12 + 1:02d}"


def first_day(ym: str) -> date:
    return date(int(ym[:4]), int(ym[4:6]), 1)


def date_ok(s: Any) -> date | None:
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return None
    s = str(s).strip()
    try:
        return date.fromisoformat(s)
    except Exception:
        return None


def ensure_hist(con: duckdb.DuckDBPyConnection) -> None:
    try:
        n = con.execute("SELECT count(*) FROM ar_hist").fetchone()[0]
        if n > 0:
            return
    except Exception:
        pass
    print("Criando tabela auxiliar ar_hist...", flush=True)
    con.execute("""
        CREATE OR REPLACE TABLE ar_hist AS
        SELECT lpad(CAST(AP_CMP AS VARCHAR),6,'0') AS ap_cmp, AP_CODUNI, AP_AUTORIZ,
               AP_UFMUN, AP_MUNPCN, AP_CEPPCN, AP_CNPJCPF, AP_CNPJMNT,
               AP_DTINIC, AP_DTFIM, AR_DTINTR, AR_DTIDEN, AR_ESTADI, AP_CIDPRI, AP_VL_AP
        FROM ar_bronze
    """)


def main() -> int:
    con = duckdb.connect(str(DB))
    con.execute("SET memory_limit='2GB'")
    ensure_hist(con)

    p = pd.read_csv(ROOT / "persus1_projetos_pesquisa_v4_macro.csv", dtype=str, keep_default_na=False)
    macro = pd.read_csv(ROOT / "macrorregioes_municipios.csv", dtype=str, keep_default_na=False)
    mun_ok = set(macro["Codigo Municipio"])

    out_rows: list[dict[str, Any]] = []
    log_rows: list[dict[str, Any]] = []

    for _, r in p.iterrows():
        idp = r["id_projeto_persus"]
        tip = r["tipologia_codigo"]
        cnes1 = str(r["cnes"]).strip().zfill(7)
        cnes2 = str(r["cnes_secundario_ou_associado"]).strip()
        cnes2 = cnes2.zfill(7) if cnes2 else ""
        cnes_list = [x for x in [cnes1, cnes2] if x]
        op = r["em_operacao_efetiva_sus_dez2026"].strip()
        excluido = r["excluido_cg"].strip().lower() in ("sim", "true", "1")
        status = r["status_atualizado_dez2026"].strip()

        # data de referência: licença completa; senão inauguração completa
        ref = date_ok(r["dt_licenca_operacao"])
        ref_fonte = "dt_licenca_operacao"
        if ref is None:
            ref = date_ok(r["dt_inauguracao_inicio_atendimento"])
            ref_fonte = "dt_inauguracao_inicio_atendimento"
        if ref is None:
            ref_fonte = "ausente"

        motivos: list[str] = []
        elegivel = False
        prior_total = prior_hist = prior_pos2019 = 0
        post_n = 0
        t0 = None
        monthly: dict[str, int] = {}
        ativo_por_cnes: dict[str, int] = {}
        n_pre = n_pre_long = n_pos = 0
        data_virada = ""
        obs: list[str] = []
        cnpj_v4 = str(r.get("cnpj", "")).strip()
        prior_cnpj_exact = prior_cnpj_root = 0
        prior_cnpj_root_cnes = ""
        cnpj_apac_distintos = ""
        cnpj_raizes_auditadas = ""
        meses_ref_t0 = ""

        if tip not in ("C", "CB"):
            motivos.append("tipologia_nao_C_CB")
        elif excluido:
            motivos.append("excluido_cg")
        elif not op.startswith("Sim"):
            motivos.append("sem_operacao_efetiva_sus")
        elif ref is None:
            motivos.append("data_referencia_ausente")

        if not motivos and ref is not None:
            ref_ym = ref.strftime("%Y%m")
            ph = ",".join("?" for _ in cnes_list)
            # APACs anteriores ao mês de referência
            prior_total = con.execute(
                f"SELECT count(*) FROM ar_hist WHERE AP_CODUNI IN ({ph}) AND ap_cmp < ?",
                [*cnes_list, ref_ym],
            ).fetchone()[0]
            prior_hist = con.execute(
                f"SELECT count(*) FROM ar_hist WHERE AP_CODUNI IN ({ph}) AND ap_cmp < '201907'",
                cnes_list,
            ).fetchone()[0]
            prior_pos2019 = prior_total - prior_hist
            # produção mensal a partir do mês de referência (até 202610)
            q = con.execute(
                f"""SELECT ap_cmp, count(*) FROM ar_hist
                    WHERE AP_CODUNI IN ({ph}) AND ap_cmp >= ? AND ap_cmp <= '202610'
                    GROUP BY 1 ORDER BY 1""",
                [*cnes_list, ref_ym],
            ).fetchall()
            monthly = {str(k): int(v) for k, v in q}
            post_n = sum(monthly.values())
            for c in cnes_list:
                ativo_por_cnes[c] = con.execute(
                    "SELECT count(*) FROM ar_hist WHERE AP_CODUNI=? AND ap_cmp >= ? AND ap_cmp <= '202610'",
                    [c, ref_ym],
                ).fetchone()[0]
            active = sorted(monthly)
            blocks: list[list[str]] = []
            if active:
                cur = [active[0]]
                for m in active[1:]:
                    if (first_day(m) - first_day(cur[-1])).days > 90:
                        blocks.append(cur)
                        cur = [m]
                    else:
                        cur.append(m)
                blocks.append(cur)
            qual = None
            for b in blocks:
                if any(int(b[i + 1][:4]) * 12 + int(b[i + 1][4:]) - (int(b[i][:4]) * 12 + int(b[i][4:])) == 1 for i in range(len(b) - 1)):
                    qual = b
                    break
            if qual:
                t0 = qual[0]
                if len(blocks) > 1 or (len(monthly) > len(qual) and t0 != active[0]):
                    obs.append(f"blocos_ativos={';'.join('-'.join([b[0], b[-1]]) for b in blocks)};t0={t0}")
            if prior_total > 0:
                motivos.append("APAC_previa")
            if t0 is None:
                motivos.append("sem_producao_recorrente")
            if t0 is not None:
                pre = [add_months(t0, k) for k in range(-12, 0)]
                pos = [add_months(t0, k) for k in range(1, 13)]
                pre_long = [add_months(t0, k) for k in range(-24, -12)]
                n_pre = sum(monthly.get(m, 0) for m in pre)
                n_pre_long = sum(monthly.get(m, 0) for m in pre_long)
                n_pos = sum(monthly.get(m, 0) for m in pos)
                if not ("202007" <= t0 <= "202510"):
                    motivos.append("fora_janela_12+12")
                # data da primeira APAC do bloco que define t0
                d = con.execute(
                    f"""SELECT min(COALESCE(
                            TRY_STRPTIME(AP_DTINIC, '%Y%m%d'),
                            TRY_STRPTIME(AR_DTINTR, '%Y%m%d'),
                            strptime(?, '%Y%m%d')
                        ))
                        FROM ar_hist WHERE AP_CODUNI IN ({ph}) AND ap_cmp = ?""",
                    [t0 + "01", *cnes_list, t0],
                ).fetchone()[0]
                data_virada = d.strftime("%Y-%m-%d") if d else date(int(t0[:4]), int(t0[4:]), 1).isoformat()
            if str(r["ibge_mun6"]).strip() not in mun_ok:
                motivos.append("territorio_sem_match")
            # executor de duplo CNES: se ambos produzem no pós, fica indefinido
            produtores = [c for c, n in ativo_por_cnes.items() if n > 0]
            if len(cnes_list) > 1 and len(produtores) > 1:
                motivos.append("cnos_executor_indefinido")
            if len(cnes_list) > 1 and len(produtores) == 1:
                obs.append(f"executor_apac={produtores[0]}")
            # inversão cronológica
            if str(r["flag_inversao_cronologica"]).strip().lower() == "sim":
                if prior_total > 0 or t0 is None:
                    obs.append("flag_inversao_cronologica=Sim; sem resolucao documental")
                else:
                    motivos.append("inversao_cronologica_nao_resolvida")
            # auditoria de CNPJ: mesmo CNPJ/raiz em APAC prévia de outro CNES e
            # variação de CNPJ dentro do próprio CNES
            if cnpj_v4:
                prior_cnpj_exact = con.execute(
                    "SELECT count(*) FROM ar_hist WHERE ap_cmp < ? AND (AP_CNPJCPF=? OR AP_CNPJMNT=?)",
                    [ref_ym, cnpj_v4, cnpj_v4],
                ).fetchone()[0]
            cnpj_apac_distintos = con.execute(
                f"""SELECT coalesce(string_agg(DISTINCT AP_CNPJCPF, '|'), '')
                    FROM ar_hist WHERE AP_CODUNI IN ({ph})
                      AND AP_CNPJCPF IS NOT NULL AND trim(AP_CNPJCPF) <> ''""",
                cnes_list,
            ).fetchone()[0]
            cnpjs = sorted(set(x for x in cnpj_apac_distintos.split("|") if x))
            roots_auditar = sorted(set(
                ([cnpj_v4[:8]] if cnpj_v4 else []) + [x[:8] for x in cnpjs if len(x) >= 8]
            ))
            cnpj_raizes_auditadas = "|".join(roots_auditar)
            if roots_auditar:
                rph = ",".join("?" for _ in roots_auditar)
                prior_cnpj_root, prior_cnpj_root_cnes = con.execute(
                    f"""SELECT count(*), coalesce(string_agg(DISTINCT AP_CODUNI, '|'), '')
                        FROM ar_hist
                        WHERE ap_cmp < ? AND AP_CODUNI NOT IN ({ph})
                          AND (left(AP_CNPJCPF,8) IN ({rph}) OR left(AP_CNPJMNT,8) IN ({rph}))""",
                    [ref_ym, *cnes_list, *roots_auditar, *roots_auditar],
                ).fetchone()
            if prior_cnpj_root > 0:
                obs.append(
                    f"CNPJ_raiz_{cnpj_raizes_auditadas}_com_{prior_cnpj_root}_APAC_previa_em_outro(s)_CNES={prior_cnpj_root_cnes}"
                )
            if prior_cnpj_exact > 0:
                obs.append(f"ATENCAO_{prior_cnpj_exact}_APAC_previa_com_mesmo_CNPJ_completo")
            if len(cnpjs) > 1:
                obs.append("CNPJ_nas_APACs_do_CNES=" + "|".join(cnpjs))
            if t0 is not None:
                meses_ref_t0 = str(
                    (int(t0[:4]) * 12 + int(t0[4:])) - (int(ref_ym[:4]) * 12 + int(ref_ym[4:]))
                )
            if not motivos:
                elegivel = True

        cnes_exec = cnes1
        if len(ativo_por_cnes) > 1:
            prod = [c for c, n in ativo_por_cnes.items() if n > 0]
            if len(prod) == 1:
                cnes_exec = prod[0]

        auditou_prior = (tip in ("C", "CB") and not excluido and op.startswith("Sim") and ref is not None)
        row_out = {
            "id_projeto_persus": idp,
            "hospital": r["instituicao_nome_persus"].strip(),
            "municipio": r["municipio"].strip(),
            "uf": r["uf"].strip(),
            "cnes": cnes1,
            "cnes_secundario": cnes2,
            "cnes_executor": cnes_exec,
            "dt_licenca_ou_inauguracao": ref.isoformat() if ref else "",
            "data_virada_primeira_apac": data_virada if elegivel else (data_virada if t0 else ""),
            "comp_zero_t0": t0 if t0 else "",
            "periodo_pre_12m": f"{add_months(t0,-12)}-{add_months(t0,-1)}" if t0 else "",
            "periodo_pos_12m": f"{add_months(t0,1)}-{add_months(t0,12)}" if t0 else "",
            "confirmado_zero_apac_previa": ("Sim" if prior_total == 0 else "Nao") if auditou_prior else "Nao auditado",
            "cod_regiao_saude": str(r["cod_regiao_saude"]).strip(),
            "cod_macrorregiao_saude": str(r["cod_macrorregiao_saude"]).strip(),
            "observacoes_auditoria": "; ".join(obs),
            "n_pre_12m": n_pre,
            "n_pre_24_13": n_pre_long,
            "n_pre_12m_ne": "Sim" if n_pre < 5 else "Nao",
            "n_pos_12m": n_pos,
            "fonte_data_referencia": ref_fonte if ref_fonte != "ausente" else "ausente",
            "tipologia_codigo": tip,
            "prior_apac_total": prior_total,
            "prior_apac_ate_201906": prior_hist,
            "prior_apac_201907_ate_ref": prior_pos2019,
            "apac_pos_ref_total": post_n,
            "flag_inversao_cronologica": r["flag_inversao_cronologica"].strip(),
            "flag_sobreposicao_macro": "Nao",
            "flag_sobreposicao_municipio": "Nao",
            "cnpj_v4": cnpj_v4,
            "prior_apac_mesmo_cnpj_completo": prior_cnpj_exact,
            "prior_apac_cnpj_raiz_em_outro_cnes": prior_cnpj_root,
            "cnes_com_apac_previa_mesma_raiz_cnpj": prior_cnpj_root_cnes,
            "cnpj_raizes_auditadas": cnpj_raizes_auditadas,
            "cnpj_nas_apac_do_cnes": cnpj_apac_distintos,
            "meses_ref_ate_t0": meses_ref_t0,
        }
        out_rows.append(row_out)
        log_rows.append({
            "id_projeto_persus": idp,
            "hospital": r["instituicao_nome_persus"].strip(),
            "tipologia_codigo": tip,
            "municipio": r["municipio"].strip(),
            "uf": r["uf"].strip(),
            "cnes": cnes1,
            "cnes_secundario": cnes2,
            "cnes_executor": cnes_exec,
            "elegivel": "Sim" if elegivel else "Nao",
            "motivo_categoria": motivos[0] if motivos else "",
            "motivos_secundarios": ";".join(motivos[1:]),
            "motivo_detalhe": "; ".join(obs),
            "ref_data": ref.isoformat() if ref else "",
            "ref_fonte": ref_fonte,
            "prior_apac_total": prior_total,
            "prior_apac_ate_201906": prior_hist,
            "prior_apac_201907_ate_ref": prior_pos2019,
            "apac_pos_ref_total": post_n,
            "comp_zero_t0": t0 if t0 else "",
            "n_pre_12m": n_pre,
            "n_pre_24_13": n_pre_long,
            "n_pos_12m": n_pos,
            "status_atualizado_dez2026": status,
            "em_operacao_efetiva_sus_dez2026": op,
        })

    df = pd.DataFrame(out_rows)
    log = pd.DataFrame(log_rows)

    elig = df[log["elegivel"].eq("Sim")].copy()
    # sobreposições entre elegíveis
    for i, a in elig.iterrows():
        for j, b in elig.iterrows():
            if i >= j:
                continue
            if not a["comp_zero_t0"] or not b["comp_zero_t0"]:
                continue
            ta, tb = a["comp_zero_t0"], b["comp_zero_t0"]
            start_a, end_a = add_months(ta, -12), add_months(ta, 12)
            start_b, end_b = add_months(tb, -12), add_months(tb, 12)
            overlap = max(start_a, start_b) <= min(end_a, end_b)
            if overlap and a["cod_macrorregiao_saude"] == b["cod_macrorregiao_saude"]:
                df.loc[df["id_projeto_persus"] == a["id_projeto_persus"], "flag_sobreposicao_macro"] = "Sim"
                df.loc[df["id_projeto_persus"] == b["id_projeto_persus"], "flag_sobreposicao_macro"] = "Sim"
            if overlap and a["municipio"] == b["municipio"] and a["uf"] == b["uf"]:
                df.loc[df["id_projeto_persus"] == a["id_projeto_persus"], "flag_sobreposicao_municipio"] = "Sim"
                df.loc[df["id_projeto_persus"] == b["id_projeto_persus"], "flag_sobreposicao_municipio"] = "Sim"

    # atualiza a saída final e o log após flags de sobreposição
    df_eleg = df[log["elegivel"].eq("Sim")].copy()
    cols = [
        "id_projeto_persus", "hospital", "municipio", "uf", "cnes", "cnes_secundario", "cnes_executor",
        "dt_licenca_ou_inauguracao", "data_virada_primeira_apac", "comp_zero_t0",
        "periodo_pre_12m", "periodo_pos_12m", "confirmado_zero_apac_previa",
        "cod_regiao_saude", "cod_macrorregiao_saude", "observacoes_auditoria",
        "n_pre_12m", "n_pre_24_13", "n_pre_12m_ne", "n_pos_12m", "fonte_data_referencia",
        "tipologia_codigo", "prior_apac_total", "prior_apac_ate_201906",
        "prior_apac_201907_ate_ref", "apac_pos_ref_total", "flag_inversao_cronologica",
        "flag_sobreposicao_macro", "flag_sobreposicao_municipio",
        "cnpj_v4", "prior_apac_mesmo_cnpj_completo", "prior_apac_cnpj_raiz_em_outro_cnes",
        "cnes_com_apac_previa_mesma_raiz_cnpj", "cnpj_raizes_auditadas",
        "cnpj_nas_apac_do_cnes", "meses_ref_ate_t0",
    ]
    df_eleg[cols].to_csv(OUT / "servicos_greenfield_elegiveis.csv", index=False, encoding="utf-8-sig")
    log.to_csv(OUT / "log_projetos_excluidos_greenfield.csv", index=False, encoding="utf-8-sig")
    df[cols].to_csv(OUT / "todos_projetos_auditados.csv", index=False, encoding="utf-8-sig")

    # resumo
    funil = log.groupby(["elegivel", "motivo_categoria"], dropna=False).size().reset_index(name="n")
    funil.to_csv(OUT / "funil_selecao.csv", index=False, encoding="utf-8-sig")
    print("Elegíveis:", len(df_eleg))
    print(log["motivo_categoria"].value_counts(dropna=False).to_string())
    print("Sobreposição macro:", int((df_eleg["flag_sobreposicao_macro"] == "Sim").sum()),
          "município:", int((df_eleg["flag_sobreposicao_municipio"] == "Sim").sum()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
