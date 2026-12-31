"""Etapa 8: artigo acadêmico em PDF (revista brasileira de saúde pública).

Lê os resultados de 05_estatistica e a tabela por serviço/grupo de 06_entregaveis
e monta 06_entregaveis/artigo_per_sus_rt.pdf com ReportLab.
Linguagem acadêmica acessível; sem nomes de variáveis ou caminhos de arquivo.
"""
from __future__ import annotations

import pathlib

import pandas as pd
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak)

ROOT = pathlib.Path(__file__).resolve().parents[1]
STAT = ROOT / "05_estatistica"
OUT = ROOT / "06_entregaveis"
FIG = OUT / "figuras"
PDF = OUT / "artigo_per_sus_rt.pdf"

FONTS = pathlib.Path(r"C:\Windows\Fonts")
pdfmetrics.registerFont(TTFont("Times", str(FONTS / "times.ttf")))
pdfmetrics.registerFont(TTFont("Times-Bold", str(FONTS / "timesbd.ttf")))
pdfmetrics.registerFont(TTFont("Times-Italic", str(FONTS / "timesi.ttf")))
pdfmetrics.registerFont(TTFont("Times-BoldItalic", str(FONTS / "timesbi.ttf")))
pdfmetrics.registerFontFamily("Times", normal="Times", bold="Times-Bold", italic="Times-Italic", boldItalic="Times-BoldItalic")

AZUL = colors.HexColor("#1F4E79")
VERM = colors.HexColor("#B84A3A")
CINZA = colors.HexColor("#4B5563")
LINHA = colors.HexColor("#BFC9D4")
FUNDO = colors.HexColor("#EEF2F6")
NOMES = {
    "C21": "Bragança Paulista/SP", "C22": "Brasília (Taguatinga)/DF", "C24": "Itajaí/SC",
    "C31": "Rondonópolis/MT", "C33": "Santo André/SP", "C35": "Mogi Guaçu/SP",
    "C36": "Tubarão/SC", "C38": "Bagé/RS", "C40": "Joaçaba/SC", "C41": "Fortaleza/CE",
    "C43": "Jacareí/SP", "C45": "Marília/SP",
}


# ----------------------------- formatação -----------------------------
def n1(x):
    try:
        if pd.isna(x):
            return "NE"
        return f"{float(x):,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return "NE"


def n0(x):
    try:
        if pd.isna(x):
            return "NE"
        return f"{int(round(float(x))):,}".replace(",", ".")
    except Exception:
        return "NE"


def n2(x):
    try:
        if pd.isna(x):
            return "NE"
        return f"{float(x):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return "NE"


def pv(p):
    try:
        if pd.isna(p):
            return "NE"
        return "<0,001" if p < 0.001 else f"{p:.3f}".replace(".", ",")
    except Exception:
        return "NE"


def sinal_pct(x):
    return f"{n1(x)}%" if x >= 0 else f"−{n1(abs(x))}%"


# ----------------------------- estilos -----------------------------
ss = getSampleStyleSheet()
S = {}
S["title"] = ParagraphStyle("title", fontName="Times-Bold", fontSize=16.5, leading=20, alignment=TA_LEFT, textColor=colors.HexColor("#14304A"), spaceAfter=4)
S["subtitle"] = ParagraphStyle("subtitle", fontName="Times-Italic", fontSize=10, leading=13, textColor=CINZA, spaceAfter=12)
S["sec"] = ParagraphStyle("sec", fontName="Times-Bold", fontSize=12.2, leading=15, textColor=AZUL, spaceBefore=13, spaceAfter=5, keepWithNext=True)
S["sub"] = ParagraphStyle("sub", fontName="Times-Bold", fontSize=10.6, leading=13.5, textColor=colors.HexColor("#14304A"), spaceBefore=9, spaceAfter=3, keepWithNext=True)
S["body"] = ParagraphStyle("body", fontName="Times", fontSize=10.5, leading=15.2, alignment=TA_JUSTIFY, spaceAfter=5)
S["bodyindent"] = ParagraphStyle("bodyindent", parent=S["body"], firstLineIndent=0.6 * cm)
S["resumo"] = ParagraphStyle("resumo", fontName="Times", fontSize=9.5, leading=12.8, alignment=TA_JUSTIFY, spaceAfter=3)
S["chave"] = ParagraphStyle("chave", fontName="Times", fontSize=9.2, leading=12, alignment=TA_LEFT, spaceAfter=3)
S["caption"] = ParagraphStyle("caption", fontName="Times", fontSize=8.6, leading=11.2, alignment=TA_JUSTIFY, textColor=colors.HexColor("#222222"), spaceBefore=2, spaceAfter=8)
S["tabcap"] = ParagraphStyle("tabcap", fontName="Times", fontSize=8.8, leading=11.4, alignment=TA_LEFT, spaceBefore=8, spaceAfter=3, keepWithNext=True)
S["cell"] = ParagraphStyle("cell", fontName="Times", fontSize=7.4, leading=8.8, alignment=TA_LEFT)
S["cellc"] = ParagraphStyle("cellc", parent=S["cell"], alignment=TA_CENTER)
S["cellr"] = ParagraphStyle("cellr", parent=S["cell"], alignment=TA_LEFT)
S["th"] = ParagraphStyle("th", fontName="Times-Bold", fontSize=7.4, leading=8.8, alignment=TA_LEFT)
S["thc"] = ParagraphStyle("thc", parent=S["th"], alignment=TA_CENTER)
S["ref"] = ParagraphStyle("ref", fontName="Times", fontSize=9.2, leading=11.8, alignment=TA_JUSTIFY, leftIndent=0.55 * cm, firstLineIndent=-0.55 * cm, spaceAfter=3)


def P(text, style="body"):
    return Paragraph(text, S[style])


def figura(nome, largura_cm, legenda):
    caminho = FIG / nome
    w, h = PILImage.open(caminho).size
    largura = largura_cm * cm
    altura = largura * h / w
    return [Spacer(1, 4), Image(str(caminho), width=largura, height=altura), Paragraph(legenda, S["caption"])]


def tabela(dados, larguras_cm, cabecalho_linhas=1, alinhamento_centro=None, fonte=7.4):
    """dados: lista de listas de strings/Paragraph; primeira(s) linha(s) = cabeçalho."""
    t = Table(dados, colWidths=[w * cm for w in larguras_cm], repeatRows=cabecalho_linhas, hAlign="LEFT")
    cmds = [
        ("FONTNAME", (0, 0), (-1, -1), "Times"),
        ("FONTSIZE", (0, 0), (-1, -1), fonte),
        ("LEADING", (0, 0), (-1, -1), fonte + 1.4),
        ("FONTNAME", (0, 0), (-1, cabecalho_linhas - 1), "Times-Bold"),
        ("TEXTCOLOR", (0, 0), (-1, cabecalho_linhas - 1), colors.HexColor("#14304A")),
        ("LINEABOVE", (0, 0), (-1, 0), 0.9, AZUL),
        ("LINEBELOW", (0, cabecalho_linhas - 1), (-1, cabecalho_linhas - 1), 0.5, AZUL),
        ("LINEBELOW", (0, -1), (-1, -1), 0.9, AZUL),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
    ]
    for r in range(cabecalho_linhas, len(dados)):
        if (r - cabecalho_linhas) % 2 == 1:
            cmds.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#F5F8FB")))
    if alinhamento_centro:
        for c in alinhamento_centro:
            cmds.append(("ALIGN", (c, 0), (c, -1), "CENTER"))
    t.setStyle(TableStyle(cmds))
    return t


# ----------------------------- dados -----------------------------
def carregar():
    tab = pd.read_csv(OUT / "tabela_servicos_grupos.csv")
    tab["id_projeto_persus"] = tab["id_projeto_persus"].astype(str)
    did = pd.read_csv(STAT / "did_resultados.csv")
    did = did[(did["coorte"] == "limpa") & (did["sensibilidade"] == "principal")].copy()
    vol = pd.read_csv(STAT / "volume_poisson.csv")
    vol = vol[vol["coorte"] == "limpa"].copy()
    absd = pd.read_csv(STAT / "absorcao_direta.csv")
    prepos = pd.read_csv(STAT / "pre_vs_pos.csv")
    prepos = prepos[prepos["coorte"] == "limpa"].copy()
    event = pd.read_csv(STAT / "event_study_mensal.csv")
    res = pd.read_csv(STAT / "resumo_geral.csv")
    clus = pd.read_csv(STAT / "sensibilidade_clusters.csv")
    green = pd.read_csv(ROOT / "02_greenfield" / "servicos_greenfield_elegiveis.csv", dtype=str, keep_default_na=False)
    npos = green.set_index("id_projeto_persus")["n_pos_12m"].astype(int).to_dict()
    tab["n_pos_12m"] = tab["id_projeto_persus"].map(npos)
    return tab, did, vol, absd, prepos, event, res, clus


# ----------------------------- documento -----------------------------
def on_page(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setStrokeColor(LINHA)
    canvas.setLineWidth(0.4)
    canvas.line(2.1 * cm, h - 1.55 * cm, w - 2.1 * cm, h - 1.55 * cm)
    canvas.setFont("Times-Italic", 8)
    canvas.setFillColor(CINZA)
    canvas.drawString(2.1 * cm, h - 1.38 * cm, "PER/SUS I e acesso geográfico à radioterapia no SUS")
    canvas.drawRightString(w - 2.1 * cm, h - 1.38 * cm, "Artigo original")
    canvas.setFont("Times", 8.5)
    canvas.drawCentredString(w / 2, 1.15 * cm, str(doc.page))
    canvas.restoreState()


def story():
    tab, did, vol, absd, prepos, event, res, clus = carregar()
    rg = res[res["base"] == "limpa"].iloc[0]
    macro = did[(did["nivel"] == "macro") & (did["desfecho"] == "dist_log1p")]
    reg = did[(did["nivel"] == "regiao") & (did["desfecho"] == "dist_log1p")]
    inter = did[(did["nivel"] == "macro") & (did["desfecho"] == "intermunicipal_pp")]
    tempo = did[(did["nivel"] == "macro") & (did["desfecho"] == "tempo_dias")]
    volm = vol[vol["nivel"] == "macro"]
    abm = absd[(absd["nivel"] == "macro") & (absd["janela"] == "post")]
    sem = tab[~tab["com_rt_previa_macro"]].copy()
    com = tab[tab["com_rt_previa_macro"]].copy()
    n_sem = len(sem); n_com = len(com)
    macro_neg = int(((macro["p"] < 0.05) & (macro["efeito"] < 0)).sum())
    macro_pos = int(((macro["p"] < 0.05) & (macro["efeito"] > 0)).sum())
    macro_ns = int((macro["p"] >= 0.05).sum())
    reg_neg = int(((reg["p"] < 0.05) & (reg["efeito"] < 0)).sum())
    reg_pos = int(((reg["p"] < 0.05) & (reg["efeito"] > 0)).sum())
    vol_sig = int(((volm["did_p"] < 0.05) & (volm["did_irr"] > 1)).sum())
    vol_sig_down = int(((volm["did_p"] < 0.05) & (volm["did_irr"] < 1)).sum())
    inter_neg = int(((inter["p"] < 0.05) & (inter["efeito"] < 0)).sum())
    inter_pos = int(((inter["p"] < 0.05) & (inter["efeito"] > 0)).sum())
    tempo_neg = int(((tempo["p"] < 0.05) & (tempo["efeito"] < 0)).sum())
    tempo_pos = int(((tempo["p"] < 0.05) & (tempo["efeito"] > 0)).sum())
    evd = event[event["desfecho"] == "dist_log1p"].groupby(["id_projeto_persus", "nivel"])["wald_leads_p"].first().reset_index()
    evd_ok = int((evd["wald_leads_p"] >= 0.05).sum()); evd_n = len(evd)
    # sensibilidade a clusters (distância, nível macro)
    cd = clus[(clus["coorte"] == "limpa") & (clus["nivel"] == "macro") & (clus["desfecho"] == "dist_log1p")]
    cm = cd.merge(macro[["id_projeto_persus", "p", "efeito"]], on="id_projeto_persus", suffixes=("_cl", "_hc3"))
    clus_sig = {}
    for k, g in cm.groupby("cluster"):
        clus_sig[k] = int((g["p_cl"] < 0.05).sum())
    volsig_cl = int(((clus[(clus["coorte"] == "limpa") & (clus["nivel"] == "macro") & (clus["desfecho"] == "volume_poisson_irr")]["p"] < 0.05)).sum())

    st = []
    st.append(P("Acesso geográfico à radioterapia e a expansão do PER/SUS I: estudo quasi-experimental de serviços de construção nova, 2019–2026", "title"))
    st.append(P("Artigo original — manuscrito para submissão a revista brasileira de saúde pública", "subtitle"))

    # RESUMO
    st.append(P("<b>Resumo</b>", "sec"))
    st.append(P(
        f"<b>Objetivo:</b> avaliar se a entrada em operação de serviços de radioterapia de construção nova do Plano de Expansão da Radioterapia no SUS (PER/SUS I) "
        f"reduziu a distância de deslocamento e alterou o fluxo intermunicipal, o volume de atendimentos e o tempo até o início do tratamento. "
        f"<b>Métodos:</b> coorte de {n0(rg['n'])} autorizações de procedimento ambulatorial (APACs) de radioterapia aprovadas no SUS entre julho de 2019 e outubro de 2026, "
        f"com residentes das 27 unidades da federação. Foram selecionados 12 serviços sem produção prévia no próprio estabelecimento, com 12 meses de observação antes e depois do início da produção recorrente. "
        f"Compararam-se residentes da macrorregião do serviço com residentes das demais macrorregiões, por diferenças em diferenças, estudo de eventos e modelos de Poisson com ajuste populacional. "
        f"Os serviços foram classificados conforme houvesse, ou não, oferta prévia de radioterapia na macrorregião. "
        f"<b>Resultados:</b> a distância mediana entre residência e serviço foi de {n1(rg['dist_mediana'])} km; {n1(rg['pct_intermunicipal'])}% dos tratamentos foram intermunicipais. "
        f"Nos 12 serviços, houve redução estatisticamente significativa da distância em {macro_neg} e aumento em {macro_pos} (mediana de {sinal_pct(macro['efeito'].median())}); "
        f"o volume cresceu em {vol_sig} serviços (razão mediana de {n2(volm['did_irr'].median())}) e a absorção direta mediana foi de {n1(abm['absorcao_pct'].median())}%. "
        f"O tempo até o tratamento não apresentou padrão consistente. "
        f"Nos {n_sem} serviços sem oferta prévia de radioterapia na macrorregião, a redução mediana da distância foi de {sinal_pct(sem['did_dist_macro_pct'].median())}, "
        f"o volume teve razão mediana de {n2(sem['volume_irr_did_macro'].median())} e a absorção foi de {n1(sem['absorcao_pct_macro'].median())}%, contra "
        f"{sinal_pct(com['did_dist_macro_pct'].median())}, razão de {n2(com['volume_irr_did_macro'].median())} e {n1(com['absorcao_pct_macro'].median())}% nos {n_com} serviços com oferta prévia. "
        f"<b>Conclusões:</b> a abertura de serviços tendeu a reduzir a distância e aumentar o volume e a absorção, sobretudo onde não havia oferta na macrorregião. "
        f"Os resultados devem ser lidos com cautela devido a sinais de tendências prévias e à possibilidade de endereços de residência registrados fora da área de origem.", "resumo"))
    st.append(P("<b>Palavras-chave:</b> Radioterapia; Acesso aos Serviços de Saúde; Planejamento em Saúde; Avaliação de Políticas Públicas; Estudos de Intervenção.", "chave"))

    # ABSTRACT
    st.append(P("<b>Abstract</b>", "sub"))
    st.append(P(
        f"<b>Objective:</b> to assess whether the opening of new radiotherapy facilities under Brazil's Radiotherapy Expansion Plan (PER/SUS I) reduced travel distance and changed "
        f"intermunicipal flows, treatment volume and time to treatment. <b>Methods:</b> cohort of {n0(rg['n'])} radiotherapy outpatient authorizations approved by the public system between July 2019 and October 2026, "
        f"with residents of all 27 states. Twelve facilities with no previous production at the same establishment were selected, with 12 months before and after the start of recurring production. "
        f"Residents of the facility's health macroregion were compared with residents of other macroregions using difference-in-differences, event study and Poisson models with population offset. "
        f"Facilities were grouped by whether radiotherapy was already available in the macroregion. <b>Results:</b> median distance was {n1(rg['dist_mediana'])} km and {n1(rg['pct_intermunicipal'])}% of treatments were intermunicipal. "
        f"Distance fell significantly in {macro_neg} facilities and rose in {macro_pos} (median {sinal_pct(macro['efeito'].median())}); volume increased in {vol_sig} (median ratio {n2(volm['did_irr'].median())}) and median direct absorption was {n1(abm['absorcao_pct'].median())}%. "
        f"In the {n_sem} facilities without prior radiotherapy in the macroregion, median distance fell {sinal_pct(sem['did_dist_macro_pct'].median())}, volume ratio was {n2(sem['volume_irr_did_macro'].median())} and absorption was {n1(sem['absorcao_pct_macro'].median())}%. "
        f"<b>Conclusions:</b> opening new services was associated with shorter travel and higher volume and absorption, especially where no prior offer existed; findings should be interpreted cautiously because of pre-trend signals and possible residence-address misclassification.", "resumo"))
    st.append(P("<b>Keywords:</b> Radiotherapy; Health Services Accessibility; Health Planning; Public Policy Evaluation; Intervention Studies.", "chave"))

    # 1 INTRODUÇÃO
    st.append(P("1. Introdução", "sec"))
    st.append(P(
        "O câncer é uma das principais causas de adoecimento e morte no Brasil, e a radioterapia é componente central do tratamento curativo e paliativo de muitos tumores. "
        "A oferta de radioterapia no Sistema Único de Saúde (SUS) é desigual no território: equipamentos e equipes concentram-se em grandes centros urbanos, enquanto regiões inteiras dependem de deslocamentos longos ou de tratamento fora do domicílio. "
        "Estudos nacionais recentes mostram que uma parcela relevante dos procedimentos de radioterapia envolve deslocamento intermunicipal e que as distâncias percorridas são muito maiores nas regiões Norte e Centro-Oeste."))
    st.append(P(
        "O Plano de Expansão da Radioterapia no SUS (PER/SUS I), instituído em 2012 e regulamentado em 2017, financiou a implantação e a ampliação de serviços, com meta de ampliar a capacidade instalada em regiões prioritárias. "
        "Avaliações do plano descreveram atrasos, exclusões de instituições e execução inferior à planejada, com aumento da capacidade nacional aquém do crescimento da incidência de câncer. "
        "A maior parte desses estudos acompanha a execução física e orçamentária dos projetos; há menos evidência sobre o que mudou no acesso dos pacientes depois que os serviços entraram em operação."))
    st.append(P(
        "Este estudo avalia o acesso geográfico a partir de dados de utilização do SUS. A hipótese é que a entrada em operação de um serviço de radioterapia em uma área sem oferta prévia reduz a distância percorrida pelos residentes e aumenta o volume de tratamentos e a absorção pelo novo serviço. "
        "A análise considera apenas serviços de construção nova, sem acelerador linear prévio no mesmo estabelecimento, e compara cada serviço com o conjunto das demais macrorregiões de saúde. "
        "Além do efeito médio, examina se o impacto difere conforme houvesse, ou não, oferta prévia de radioterapia na macrorregião."))

    # 2 MÉTODOS
    st.append(P("2. Métodos", "sec"))
    st.append(P("2.1 Desenho e fonte de dados", "sub"))
    st.append(P(
        "Estudo quasi-experimental de diferenças em diferenças com adoção escalonada, tendo como unidade cada autorização de procedimento ambulatorial (APAC) de radioterapia aprovada no SUS. "
        "Não houve deduplicação por paciente: cada linha corresponde a uma APAC, e todos os códigos de diagnóstico foram mantidos. "
        "Os dados vêm do Sistema de Informações Ambulatoriais (SIA/SUS), arquivos de APAC de radioterapia, de julho de 2019 a outubro de 2026. "
        "Foram convertidos 4.355 arquivos, com 3,2 milhões de linhas históricas desde 2012; a coorte do estudo tem 1.132.463 APACs. "
        "Após a exclusão de 2.864 registros com inconsistências de geocodificação (coordenadas fora do estado, distâncias intramunicipais acima de 100 km, outliers acima de 2.500 km ou município sem correspondência no mapa oficial), a base analítica ficou com 1.129.599 APACs."))
    st.append(P(
        "Os arquivos do SIA são organizados pela unidade da federação (UF) do estabelecimento que executou e faturou o procedimento, e não pela UF de residência. "
        "Por isso, UFs que não tinham produção local própria em parte ou em todo o período não possuem arquivo próprio: Roraima em nenhum mês, Amapá até novembro de 2025, Acre até maio de 2021 e Sergipe até abril de 2020. "
        "Isso não significa ausência de acesso: os residentes dessas UFs tratados em outros estados aparecem na coorte pela UF de residência. As 27 UFs estão representadas como origem, e 26 como local de execução. "
        "A série termina em outubro de 2026, última competência publicada até a extração; as competências de novembro e dezembro de 2026 ainda não estavam disponíveis."))
    st.append(P(
        "A distância entre a residência e o serviço foi calculada pela fórmula de Haversine, a partir do endereço postal declarado na APAC (origem) e do endereço do estabelecimento executante (destino). "
        "Os endereços foram geocodificados com o Cadastro Nacional de Endereços para Fins Estatísticos (CNEFE) de 2022, por CEP completo, CEP de cinco dígitos ou, na falta de ambos, pela sede municipal. "
        "Para o destino, priorizou-se o CEP físico do serviço de radioterapia informado no projeto do PER/SUS; na ausência, usou-se o endereço do estabelecimento no Cadastro Nacional de Estabelecimentos de Saúde, com recurso à sede municipal em cinco casos. "
        "O deslocamento foi classificado como intermunicipal quando residência e serviço estavam em municípios diferentes."))

    st.append(P("2.2 Seleção dos serviços", "sub"))
    st.append(P(
        "Partiu-se dos projetos do PER/SUS I e selecionaram-se os serviços de construção nova em operação efetiva no SUS. "
        "Foram exigidos: nenhuma APAC de radioterapia no mesmo estabelecimento antes do início da operação; produção recorrente, definida como o primeiro bloco com pelo menos dois meses consecutivos de atendimento, ignorando meses isolados separados por mais de 90 dias; "
        "e janela completa de 12 meses antes e 12 meses depois do primeiro mês desse bloco (t=0), com t=0 entre julho de 2020 e outubro de 2025. "
        "O mês t=0 foi excluído das comparações. A Figura 1 resume o funil: dos 100 projetos, 41 eram de construção nova em operação efetiva; após a auditoria de produção prévia, recorrência e janela, restaram 12 serviços (Tabela 1). "
        "A elegibilidade foi definida apenas pelo estabelecimento e pela produção assistencial, sem uso de razão social ou vínculo administrativo."))
    st.extend(figura("artigo_fig5_fluxograma.png", 13.0,
                     "<b>Figura 1.</b> Seleção dos serviços de radioterapia de construção nova do PER/SUS I elegíveis para a avaliação. "
                     "Fonte: elaboração própria a partir da planilha de projetos do PER/SUS I e do SIA/SUS."))
    st.append(P(
        "Os 12 serviços foram divididos em dois grupos conforme a oferta prévia de radioterapia na macrorregião de saúde: com RT prévia na macrorregião (existência de ao menos um estabelecimento com APAC de radioterapia faturada na macrorregião nos 12 meses anteriores ao t=0, exceto o próprio serviço) e sem RT prévia na macrorregião. "
        "A classificação usa a localização do estabelecimento executante, medida independente do endereço de residência dos pacientes. "
        "Nove serviços tinham oferta prévia na macrorregião; quatro deles tinham oferta no próprio município e cinco tinham oferta em outro município da macrorregião. Três serviços não tinham nenhuma oferta na macrorregião."))

    st.append(P("2.3 Desfechos e análise estatística", "sub"))
    st.append(P(
        "Os desfechos foram: distância em quilômetros entre residência e serviço; ocorrência de deslocamento intermunicipal; tempo entre o diagnóstico e o início do tratamento, em dias; volume de APACs de residentes da área de origem; e absorção direta, definida como a proporção das APACs de residentes da área tratada no primeiro ano após t=0 que foi realizada no novo serviço. "
        "O tempo diagnóstico-tratamento foi analisado apenas como indicador descritivo e de associação, sem adoção do limite legal de 60 dias."))
    st.append(P(
        "Para cada serviço, compararam-se os residentes da macrorregião do serviço (tratados) com os residentes das demais macrorregiões (comparador), nos 12 meses anteriores e nos 12 meses posteriores ao t=0. "
        "Calcularam-se medianas, intervalos interquartis, médias e percentis; as diferenças de medianas foram testadas por Mann-Whitney e por bootstrap com 2.000 réplicas. "
        "O efeito principal foi estimado por diferenças em diferenças em modelo linear com transformação logarítmica de 1 + distância em km e erros padrão robustos à heterocedasticidade, sendo expresso como variação percentual aproximada. "
        "Modelos lineares em km, em pontos percentuais para o deslocamento intermunicipal e em dias para o tempo complementaram a análise. "
        "O volume foi modelado por Poisson com offset populacional (população do IBGE de 2022), comparando áreas de origem e os dois períodos, com razões de taxas e intervalos de confiança de 95%."))
    st.append(P(
        "A hipótese de tendências paralelas foi examinada por estudo de eventos mensal, com o mês anterior ao t=0 como referência e teste conjunto dos coeficientes dos 11 meses prévios. "
        "Como sensibilidade, os erros padrão foram agrupados por município e por região de saúde de residência, e o conjunto dos serviços foi restrito aos deslocamentos intermunicipais. "
        "As comparações entre os grupos de oferta prévia são descritivas: o grupo sem RT prévia na macrorregião tem apenas três serviços, insuficiente para teste formal de modificação de efeito. "
        "O nível de significância foi de 5%; as análises foram feitas em Python, com semente fixa para bootstrap. "
        "Por se tratar de dados secundários, de domínio público e sem identificação individual, o estudo não envolveu contato com pacientes."))

    # 3 RESULTADOS
    st.append(P("3. Resultados", "sec"))
    st.append(P("3.1 Serviços e perfil da coorte", "sub"))
    st.append(P(
        f"A base analítica incluiu {n0(rg['n'])} APACs de radioterapia. A distância mediana entre residência e serviço foi de {n1(rg['dist_mediana'])} km (intervalo interquartil de {n1(rg['dist_p25'])} a {n1(rg['dist_p75'])} km), "
        f"a média foi de {n1(rg['dist_media'])} km e 90% dos registros estavam até {n1(rg['dist_p90'])} km. Cerca de {n1(rg['pct_intra_municipal'])}% dos tratamentos ocorreram no próprio município e {n1(rg['pct_intermunicipal'])}% envolveram deslocamento intermunicipal. "
        f"O tempo mediano entre diagnóstico e início do tratamento foi de {n1(rg['tempo_mediana_dias'])} dias, com percentil 90 de {n1(rg['tempo_p90_dias'])} dias."))
    cab = ["Serviço", "Município/UF", "Início (t=0)", "Grupo", "RT na macro (estab.)", "RT no município (estab.)", "N pós 12 meses"]
    dados = [[Paragraph(c, S["th"]) for c in cab]]
    for _, r in tab.iterrows():
        dados.append([
            Paragraph(r["id_projeto_persus"], S["cell"]),
            Paragraph(NOMES.get(r["id_projeto_persus"], f"{r['municipio']}/{r['uf']}"), S["cell"]),
            Paragraph(str(r["t0"])[:4] + "-" + str(r["t0"])[4:], S["cellc"]),
            Paragraph(r["grupo_rt_previa_macro"].replace(" na macrorregião", " na macro"), S["cell"]),
            Paragraph(str(int(r["oferta_rt_macro_pre"])), S["cellc"]),
            Paragraph(str(int(r["oferta_rt_municipio_pre"])), S["cellc"]),
            Paragraph(n0(r["n_pos_12m"]), S["cellc"]),
        ])
    st.append(P("<b>Tabela 1.</b> Serviços de radioterapia de construção nova do PER/SUS I incluídos no estudo, grupo de oferta prévia e número de tratamentos no primeiro ano após o início (t=0).", "tabcap"))
    st.append(tabela(dados, [1.15, 3.8, 1.55, 4.5, 1.55, 1.65, 1.55], alinhamento_centro=[2, 4, 5, 6]))
    st.append(P("Fonte: SIA/SUS e planilha de projetos do PER/SUS I. Grupo definido pela existência de estabelecimento com APAC de radioterapia na macrorregião nos 12 meses anteriores ao t=0, excluído o próprio serviço. "
               "N pós 12 meses = APACs de residentes da macrorregião realizadas em qualquer serviço no primeiro ano após t=0.", "caption"))

    # 3.2 distância
    st.append(P("3.2 Distância de deslocamento", "sub"))
    st.append(P(
        f"No nível de macrorregião, o efeito das diferenças em diferenças indicou redução estatisticamente significativa da distância em {macro_neg} dos 12 serviços e aumento em {macro_pos}; "
        f"em {macro_ns} não houve diferença estatisticamente significativa. A mediana dos efeitos foi de {sinal_pct(macro['efeito'].median())}, variando de {sinal_pct(macro['efeito'].min())} a {sinal_pct(macro['efeito'].max())} (Tabela 2 e Figura 2). "
        f"As maiores reduções ocorreram em Rondonópolis (C31, {sinal_pct(macro.loc[macro['id_projeto_persus']=='C31','efeito'].iloc[0])}), Itajaí (C24, {sinal_pct(macro.loc[macro['id_projeto_persus']=='C24','efeito'].iloc[0])}) e Joaçaba (C40, {sinal_pct(macro.loc[macro['id_projeto_persus']=='C40','efeito'].iloc[0])}). "
        f"A única elevação significativa foi em Santo André (C33, {sinal_pct(macro.loc[macro['id_projeto_persus']=='C33','efeito'].iloc[0])}). "
        f"No nível de região de saúde, a redução foi significativa em {reg_neg} serviços e o aumento em {reg_pos}, com mediana de {sinal_pct(reg['efeito'].median())}."))
    cab = ["Serviço", "Macrorregião: variação (%)", "IC 95%", "p", "Região de saúde: variação (%)", "IC 95%", "p"]
    dados = [[Paragraph(c, S["th"]) for c in cab]]
    for _, r in tab.iterrows():
        dados.append([
            Paragraph(r["id_projeto_persus"], S["cell"]),
            Paragraph(sinal_pct(r["did_dist_macro_pct"]), S["cellc"]),
            Paragraph(f"{sinal_pct(r['did_dist_macro_ci_low'])} a {sinal_pct(r['did_dist_macro_ci_high'])}", S["cellc"]),
            Paragraph(pv(r["did_dist_macro_p"]), S["cellc"]),
            Paragraph(sinal_pct(r["did_dist_regiao_pct"]), S["cellc"]),
            Paragraph(f"{sinal_pct(r['did_dist_regiao_ci_low'])} a {sinal_pct(r['did_dist_regiao_ci_high'])}", S["cellc"]),
            Paragraph(pv(r["did_dist_regiao_p"]), S["cellc"]),
        ])
    st.append(P("<b>Tabela 2.</b> Efeito das diferenças em diferenças sobre a distância entre residência e serviço, por serviço e nível geográfico.", "tabcap"))
    st.append(tabela(dados, [1.2, 2.5, 3.0, 1.1, 2.5, 3.0, 1.1], alinhamento_centro=[1, 2, 3, 4, 5, 6]))
    st.append(P("Fonte: SIA/SUS. Efeito expresso como variação percentual aproximada da distância, a partir de modelo com transformação logarítmica de 1 + distância (km) e erros padrão robustos. IC 95% = intervalo de confiança de 95%.", "caption"))
    st.extend(figura("artigo_fig1_forest.png", 16.0,
                     "<b>Figura 2.</b> Efeito das diferenças em diferenças sobre a distância entre residência e serviço, por serviço e nível geográfico. "
                     "Cada ponto é a estimativa pontual e a linha horizontal, o intervalo de confiança de 95%. Cores indicam a existência de oferta prévia de radioterapia na macrorregião. Fonte: SIA/SUS."))

    # 3.3 fluxo, volume, absorção
    st.append(P("3.3 Deslocamento intermunicipal, volume e absorção direta", "sub"))
    st.append(P(
        f"O deslocamento intermunicipal diminuiu significativamente em {inter_neg} serviços e aumentou em {inter_pos}, com mediana de {n1(inter['efeito'].median())} pontos percentuais (Tabela 3). "
        f"Na macrorregião, o volume de APACs de residentes cresceu significativamente em {vol_sig} serviços (razão mediana de {n2(volm['did_irr'].median())}; nenhum com redução significativa). "
        f"Os maiores crescimentos ocorreram em Itajaí (razão de {n1(volm.loc[volm['id_projeto_persus']=='C24','did_irr'].iloc[0])}), Joaçaba ({n1(volm.loc[volm['id_projeto_persus']=='C40','did_irr'].iloc[0])}) e Rondonópolis ({n1(volm.loc[volm['id_projeto_persus']=='C31','did_irr'].iloc[0])}). "
        f"A absorção direta no novo serviço, no primeiro ano, teve mediana de {n1(abm['absorcao_pct'].median())}%, variando de {n1(abm['absorcao_pct'].min())}% a {n1(abm['absorcao_pct'].max())}%."))
    cab = ["Serviço", "Intermunicipal<br/>(p.p.)", "IC 95%", "p", "Volume<br/>pós/pré", "Razão<br/>do DiD", "IC 95%", "p", "Absorção<br/>(%)"]
    dados = [[Paragraph(c, S["th"]) for c in cab]]
    v = vol[vol["nivel"] == "macro"].set_index("id_projeto_persus")
    for _, r in tab.iterrows():
        idp = r["id_projeto_persus"]
        dados.append([
            Paragraph(idp, S["cell"]),
            Paragraph(f"{n1(r['did_interm_pp_macro'])}", S["cellc"]),
            Paragraph(f"{n1(r['did_interm_pp_macro_ci_low'])} a {n1(r['did_interm_pp_macro_ci_high'])}", S["cellc"]),
            Paragraph(pv(r["did_interm_pp_macro_p"]), S["cellc"]),
            Paragraph(n2(v.loc[idp, "irr_trat_post_pre"]), S["cellc"]),
            Paragraph(n2(r["volume_irr_did_macro"]), S["cellc"]),
            Paragraph(f"{n2(r['volume_irr_did_ci_low'])} a {n2(r['volume_irr_did_ci_high'])}", S["cellc"]),
            Paragraph(pv(r["volume_irr_did_p"]), S["cellc"]),
            Paragraph(n1(r["absorcao_pct_macro"]), S["cellc"]),
        ])
    st.append(P("<b>Tabela 3.</b> Deslocamento intermunicipal, volume de tratamento e absorção direta no novo serviço, nível de macrorregião de saúde.", "tabcap"))
    st.append(tabela(dados, [1.2, 1.95, 2.1, 1.05, 1.4, 1.3, 2.1, 1.05, 1.3], alinhamento_centro=[1, 2, 3, 4, 5, 6, 7, 8]))
    st.append(P("Fonte: SIA/SUS. Intermunicipal: diferença em pontos percentuais pelo modelo de diferenças em diferenças (erros robustos). Volume: razão pós/pré no grupo tratado e razão do DiD por Poisson com ajuste populacional. "
               "Absorção: proporção das APACs de residentes da macrorregião realizadas no novo serviço no primeiro ano. IC 95% = intervalo de confiança de 95%.", "caption"))

    # 3.4 tempo e event study
    st.append(P("3.4 Tempo até o tratamento e evolução mensal", "sub"))
    st.append(P(
        f"O tempo entre diagnóstico e início do tratamento não apresentou padrão consistente: houve redução significativa em {tempo_neg} serviço (C22, {n1(tempo.loc[tempo['id_projeto_persus']=='C22','efeito'].iloc[0])} dias) e aumento significativo em {tempo_pos} "
        f"(C35, C36 e C40, entre {n1(tempo.loc[tempo['id_projeto_persus'].isin(['C35','C36','C40']),'efeito'].min())} e {n1(tempo.loc[tempo['id_projeto_persus'].isin(['C35','C36','C40']),'efeito'].max())} dias); nos demais, as diferenças não foram significativas. "
        "A Figura 3 mostra o estudo de eventos mensal da distância. Nos serviços sem oferta prévia na macrorregião, a queda ocorre de forma imediata e se mantém em quase todos os meses após o início; "
        "a Figura 4 apresenta as trajetórias mensais da distância mediana desses três serviços, com redução sustentada da distância no grupo tratado em relação ao comparador."))
    st.extend(figura("artigo_fig2_event_study.png", 16.0,
                     "<b>Figura 3.</b> Estudo de eventos mensal da distância, por serviço, nível de macrorregião de saúde. Coeficientes de interação entre período e área tratada, com intervalo de confiança de 95%; "
                     "o mês anterior ao início (t=−1) é a referência e o mês t=0 foi excluído. Valores negativos indicam menor distância que a tendência do comparador. Fonte: SIA/SUS."))
    st.extend(figura("artigo_fig3_trajetorias_sem_rt.png", 16.0,
                     "<b>Figura 4.</b> Distância mediana mensal entre residência e serviço nos três serviços sem oferta prévia de radioterapia na macrorregião: área tratada (residentes da macrorregião) e comparador (residentes das demais macrorregiões). "
                     "A linha vertical pontilhada marca o início da produção (t=0). Fonte: SIA/SUS."))
    # event study text
    st.append(P(
        f"O teste conjunto dos coeficientes dos meses anteriores ao início não rejeitou a hipótese de tendências paralelas (p≥0,05) em {evd_ok} das {evd_n} combinações de serviço e nível geográfico. "
        "Nos três serviços sem oferta prévia na macrorregião, o teste rejeitou ao nível de 5% no nível de macrorregião, embora as oscilações prévias sejam de pequena magnitude quando comparadas à queda observada após o início. "
        "Em um dos serviços, no nível de região de saúde, alguns meses não tinham observações suficientes, com estimativas instáveis."))

    # 3.5 grupos
    st.append(P("3.5 Oferta prévia de radioterapia na macrorregião", "sub"))
    st.append(P(
        f"Os {n_sem} serviços sem oferta prévia de radioterapia na macrorregião (C24, C31 e C40) concentraram os maiores efeitos (Tabela 4 e Figura 5). "
        f"Nesse grupo, a redução mediana da distância foi de {sinal_pct(sem['did_dist_macro_pct'].median())}, com os três serviços significativos; o volume teve razão mediana de {n2(sem['volume_irr_did_macro'].median())} e a absorção direta mediana foi de {n1(sem['absorcao_pct_macro'].median())}%. "
        f"Antes do início, a distância mediana nesses serviços era de {n1(sem['dist_pre_macro_mediana_km'].median())} km e 100% dos tratamentos eram intermunicipais. "
        f"Nos {n_com} serviços com oferta prévia na macrorregião, a mediana foi de {sinal_pct(com['did_dist_macro_pct'].median())}, com {int(((com['did_dist_macro_p'] < 0.05) & (com['did_dist_macro_pct'] < 0)).sum())} reduções significativas, "
        f"uma elevação (C33), dois resultados sem significância e razão mediana de volume de {n2(com['volume_irr_did_macro'].median())}; a absorção mediana foi de {n1(com['absorcao_pct_macro'].median())}%."))
    cab = ["Grupo", "Serviços<br/>(n)", "Distância:<br/>mediana", "Redução<br/>signif.", "Volume:<br/>razão mediana", "Aumento<br/>signif.", "Absorção<br/>mediana (%)", "Distância<br/>pré (km)", "Interm.<br/>pré (%)"]
    dados = [[Paragraph(c, S["th"]) for c in cab]]
    for grp_lab, sub in [("Sem RT prévia na macro", sem), ("Com RT prévia na macro", com)]:
        dados.append([
            Paragraph(grp_lab, S["cell"]),
            Paragraph(str(len(sub)), S["cellc"]),
            Paragraph(sinal_pct(sub["did_dist_macro_pct"].median()), S["cellc"]),
            Paragraph(f"{int(((sub['did_dist_macro_p'] < 0.05) & (sub['did_dist_macro_pct'] < 0)).sum())}/{len(sub)}", S["cellc"]),
            Paragraph(n2(sub["volume_irr_did_macro"].median()), S["cellc"]),
            Paragraph(f"{int(((sub['volume_irr_did_p'] < 0.05) & (sub['volume_irr_did_macro'] > 1)).sum())}/{len(sub)}", S["cellc"]),
            Paragraph(n1(sub["absorcao_pct_macro"].median()), S["cellc"]),
            Paragraph(n1(sub["dist_pre_macro_mediana_km"].median()), S["cellc"]),
            Paragraph(n1(sub["pct_interm_pre_macro"].median()), S["cellc"]),
        ])
    st.append(P("<b>Tabela 4.</b> Resumo dos resultados por grupo de oferta prévia de radioterapia na macrorregião de saúde.", "tabcap"))
    st.append(tabela(dados, [2.7, 1.2, 1.55, 1.35, 1.55, 1.35, 1.45, 1.35, 1.35], alinhamento_centro=[1, 2, 3, 4, 5, 6, 7, 8]))
    st.append(P("Fonte: SIA/SUS. Distância: efeito percentual do DiD no nível de macrorregião. Volume: razão de taxas do DiD por Poisson. Absorção: proporção dos tratamentos de residentes da macrorregião realizados no novo serviço no primeiro ano. "
               "Grupo definido pela existência de estabelecimento com APAC de radioterapia na macrorregião nos 12 meses anteriores ao t=0, excluído o próprio serviço.", "caption"))
    st.extend(figura("artigo_fig4_grupos.png", 16.0,
                     "<b>Figura 5.</b> Efeito sobre distância (A), razão de volume (B) e absorção direta (C) por serviço, ordenados pelos grupos de oferta prévia de radioterapia na macrorregião. "
                     "Em A, valores negativos indicam redução da distância; em B, a linha vertical marca a razão 1 (nenhum efeito); em C, a proporção de tratamentos realizados no novo serviço. Fonte: SIA/SUS."))

    # 3.6 sensibilidade
    st.append(P("3.6 Sensibilidade", "sub"))
    st.append(P(
        f"Os resultados por serviço não mudaram com a restrição aos deslocamentos intermunicipais nem com a verificação de sobreposição de janelas, que não ocorreu em nenhum município ou macrorregião. "
        f"Com erros padrão agrupados por município de residência, a redução da distância permaneceu significativa em {clus_sig.get('municipio_origem', 0)} dos 10 serviços que eram significativos no nível de macrorregião; com agrupamento por região, em {clus_sig.get('regiao_origem', 0)}. "
        f"Para o volume, o agrupamento por área de origem manteve {volsig_cl} serviços com aumento significativo. "
        "Assim, as estimativas pontuais são estáveis, mas a precisão dos efeitos de distância depende da estrutura de correlação dentro das áreas de residência."))

    # 4 DISCUSSÃO
    st.append(P("4. Discussão", "sec"))
    st.append(P(
        "O estudo encontrou que a entrada em operação de serviços de radioterapia de construção nova esteve associada à redução da distância percorrida pelos residentes das macrorregiões onde foram implantados e ao aumento do volume de tratamentos e da absorção pelo novo serviço. "
        "O efeito não foi uniforme: concentrou-se nos três serviços implantados em macrorregiões que não tinham nenhum estabelecimento com radioterapia faturada nos 12 meses anteriores, e foi menor e mais heterogêneo onde já havia oferta. "
        "Os resultados são coerentes com a literatura nacional que documenta grandes distâncias de deslocamento para radioterapia no SUS e desigualdades regionais persistentes."))
    st.append(P(
        "A magnitude observada nos serviços sem oferta prévia na macrorregião é expressiva: a distância mediana caiu de forma pronunciada em Itajaí, Rondonópolis e Joaçaba, com efeito mediano de −77% e absorção direta superior a três quartos dos tratamentos de residentes no primeiro ano. "
        "Rondonópolis ilustra o caso mais extremo: a distância mediana prévia era de quase 191 km, todos os tratamentos eram intermunicipais e, após o início, a distância caiu para cerca de 31 km. "
        "Nesses locais, o novo serviço passa a ser a primeira oferta de radioterapia da macrorregião, o que reduz a necessidade de viagens longas e a dependência de serviços de referência distantes."))
    st.append(P(
        "Onde já havia oferta na macrorregião, o padrão foi mais variado. Em alguns serviços, a distância caiu de forma relevante e a absorção foi intermediária, indicando que o novo equipamento passou a atender residentes que antes se deslocavam para outros municípios da própria macrorregião. "
        "Em outros, não houve efeito sobre distância, mas houve aumento de volume, compatível com ampliação da capacidade e redução de filas. "
        "Santo André foi o único serviço com aumento significativo da distância média estimada; uma explicação possível é a atração de residentes de outras áreas para o novo serviço, o que altera a composição dos fluxos e pode elevar a distância média sem piora do acesso local. "
        "Fortaleza, que já tinha oferta consolidada, não mostrou efeito sobre distância ou volume, sugerindo que a nova capacidade foi absorvida dentro de uma rede já existente."))
    st.append(P(
        "A ausência de padrão consistente no tempo diagnóstico-tratamento reforça que a expansão geográfica não se traduz automaticamente em menor tempo de espera. "
        "O tempo depende de acesso à consulta, estadiamento, regulação, fila do serviço e disponibilidade de profissionais, dimensões que não são capturadas pela distância. "
        "Da mesma forma, o volume e a absorção direta são medidas de utilização, não de necessidade ou de desfecho clínico; crescimento do volume pode refletir demanda reprimida, mas também maior oferta de procedimentos."))
    st.append(P(
        "A classificação por oferta na macrorregião mostrou-se mais informativa do que a classificação por volume de residentes. "
        "Parte dos pacientes pode ser cadastrada com endereço de outro município ou região, prática frequente no SUS, o que desloca volumes entre áreas e torna o volume atribuído à residência um critério frágil. "
        "A oferta, ao contrário, é observada pela localização do estabelecimento que fatura o procedimento: os três serviços sem oferta prévia estavam em áreas com produção própria zero no período anterior e tinham trajetórias prévias de deslocamento longas. "
        "Ainda assim, o erro de endereço pode afetar os desfechos calculados por residência, diluindo ou distorcendo as estimativas de distância e volume; a classificação por oferta não corrige esse problema."))
    st.append(P(
        "Além disso, o estudo de eventos mostrou sinais de tendências prévias em parte dos serviços, incluindo os três sem oferta prévia na macrorregião. "
        "As oscilações anteriores ao início, porém, foram pequenas em relação à queda observada depois, e os resultados de volume, absorção e fluxo apontam na mesma direção. "
        "A leitura mais adequada é que os efeitos são grandes em ordem de magnitude e consistentes em direção, mas as estimativas pontuais de distância devem ser interpretadas com margem de incerteza."))
    st.append(P("4.1 Implicações para a gestão e para a política", "sub"))
    st.append(P(
        "Para o planejamento do SUS, os resultados sustentam que a expansão da radioterapia deve priorizar macrorregiões sem nenhuma oferta, onde o ganho de acesso geográfico tende a ser maior. "
        "A abertura de serviços em áreas já assistidas pode ampliar capacidade e reduzir filas, mas não necessariamente encurta distâncias. "
        "A absorção direta dos novos serviços foi elevada já no primeiro ano, o que sugere que a oferta adicional foi rapidamente utilizada e que a capacidade ociosa não foi o problema principal. "
        "A gestão pode usar indicadores simples, como distância mediana, proporção de deslocamento intermunicipal e absorção do novo serviço, para monitorar o efeito da abertura e identificar áreas que continuam dependendo de viagens longas."))
    st.append(P(
        "Também é recomendável qualificar o registro do endereço de residência nas APACs e integrar os dados assistenciais a sistemas de regulação e transporte sanitário. "
        "Sem isso, parte do efeito das políticas de expansão fica mascarada por erro de cadastro, e o planejamento pode alocar recursos com base em fluxos aparentes e não reais."))
    st.append(P("4.2 Limitações", "sub"))
    st.append(P(
        "Este estudo tem limitações. A primeira é a possibilidade de tendências prévias não paralelas, detectada em parte das combinações, o que limita a interpretação causal estrita. "
        "A segunda é o erro de endereço de residência, que pode mover pacientes entre áreas tratadas e comparadoras; os arquivos do SIA registram o endereço informado, e não necessariamente o local de moradia habitual. "
        "Terceiro, o grupo sem oferta prévia na macrorregião tem apenas três serviços, o que impede testes formais de heterogeneidade e limita a generalização. "
        "Quarto, a distância foi calculada entre coordenadas aproximadas de CEP, com uso de sede municipal em alguns casos, e não há coordenada exata de todos os equipamentos. "
        "Quinto, a unidade é a APAC, e não o paciente; um mesmo paciente pode ter várias autorizações, o que precisa ser considerado na interpretação dos volumes. "
        "Sexto, não foram controladas a oferta de outros serviços, a demanda reprimida, o estadiamento, o tipo de tumor ou a modalidade de tratamento. "
        "Sétimo, o período termina em outubro de 2026, última competência publicada; apenas um serviço tem o primeiro ano completo até essa borda. "
        "Por fim, a cobertura do SIA-AR é organizada pela UF de execução, e não pela residência; residentes de UFs sem produção local são captados quando tratados em outros estados, mas podem estar sub-representados em seus territórios."))
    st.append(P("4.3 Leitura prática", "sub"))
    st.append(P(
        "Em termos práticos, o estudo mostra que o PER/SUS I, nos serviços que efetivamente entraram em operação, ampliou o acesso geográfico onde a oferta era ausente e aumentou o volume de tratamentos onde havia demanda. "
        "O ganho não foi homogêneo nem automático: dependeu de haver ou não oferta prévia na macrorregião, e não se traduziu em redução consistente do tempo até o tratamento. "
        "Para gestores, a principal mensagem é que a expansão da capacidade deve ser acompanhada de planejamento regional, transporte sanitário e monitoramento do acesso por residência; para pesquisadores, a principal recomendação é combinar dados de APAC com registros de pacientes e informações de regulação para reduzir a incerteza."))

    # 5 CONCLUSÃO
    st.append(P("5. Conclusões", "sec"))
    st.append(P(
        "Nos 12 serviços de radioterapia de construção nova do PER/SUS I avaliados, a entrada em operação associou-se a redução da distância de deslocamento em 9 serviços, aumento do volume de APACs de residentes em 7 e absorção direta mediana de 22,6% no primeiro ano. "
        "Os efeitos foram mais intensos nos três serviços sem oferta prévia de radioterapia na macrorregião, com redução mediana de 77% da distância, razão mediana de volume de 5,7 e absorção de 87%. "
        "O tempo diagnóstico-tratamento não apresentou resposta consistente. "
        "A expansão mostrou-se capaz de melhorar o acesso geográfico onde a oferta era ausente, mas a interpretação causal dos tamanhos de efeito deve considerar indícios de tendências prévias e a qualidade do registro de residência. "
        "Qualificar o cadastro de endereço e avaliar os serviços com acompanhamento contínuo são passos necessários para estimativas mais precisas e para o planejamento de novas etapas da expansão."))

    # REFERÊNCIAS
    st.append(P("Referências", "sec"))
    refs = [
        "Instituto Nacional de Câncer José Alencar Gomes da Silva. Estimativa 2023: incidência de câncer no Brasil. Rio de Janeiro: INCA; 2022.",
        "Brasil. Ministério da Saúde. Portaria nº 931, de 10 de maio de 2012. Institui o Plano de Expansão da Radioterapia no Sistema Único de Saúde (PER/SUS). Diário Oficial da União, Brasília, DF, 11 maio 2012.",
        "Brasil. Ministério da Saúde. Portaria de Consolidação nº 5, de 28 de setembro de 2017. Consolidação das normas sobre as ações e os serviços de saúde do Sistema Único de Saúde (arts. 668 a 678: Plano de Expansão da Radioterapia no SUS). Diário Oficial da União, Brasília, DF, 3 out. 2017.",
        "Brasil. Ministério da Saúde. Portaria nº 3.283, de 4 de dezembro de 2017. Dispõe sobre o Plano de Expansão da Radioterapia no Sistema Único de Saúde. Diário Oficial da União, Brasília, DF, 5 dez. 2017.",
        "Viani GA, Gouveia AG, Bratti VF, Pavoni JF, Sullivan R, Hopman WM, et al. Prioritising locations for radiotherapy equipment in Brazil: a cross-sectional, population-based study and development of a LINAC shortage index. Lancet Oncol. 2022;23(4):531-539.",
        "Hanna SA, Gouveia AG, Moraes FY, Rosa AA, Viani GA, Massuda A. Lessons from the Brazilian radiotherapy expansion plan: a project database study. Lancet Reg Health Am. 2022;14:100333.",
        "Gouveia AG, Viani GA, Bratti VF, Marta GN, Hanna SA, Jacinto AA, et al. Challenges in building radiotherapy capacity: a longitudinal study evaluating eight years of the Brazilian radiotherapy expansion plan. J Cancer Policy. 2024;39:100459.",
        "Silva RGDD, Araujo CAS. Radiotherapy services in Brazil: current scenario, challenges, and proposals for solutions. Cad Saúde Pública. 2025;41(8):e00127324.",
        "Moraes FY, Starling MTM, Bratti VF, Del Rosso D, Viani GA, et al. Geographic and sociodemographic disparities in access to radiation therapy in Brazil: a nationwide cross-sectional study (2017-2022). Int J Radiat Oncol Biol Phys. 2026;125(4):1001-1007.",
        "Duarte LS, Shirassu MM, Ribeiro AG, Murta-Nascimento C, et al. Regionalization and regulation: impact on access to cancer treatment. Rev Saúde Pública. 2026;60:e9.",
        "Roth J, Sant'Anna PHC, Bilinski A, Poe J. What's trending in difference-in-differences? A synthesis of the recent econometrics literature. J Econom. 2023;235(2):2218-2244.",
        "Cameron AC, Miller DL. A practitioner's guide to cluster-robust inference. J Hum Resour. 2015;50(2):317-372.",
        "Brasil. Ministério da Saúde. Secretaria de Atenção à Saúde. Departamento de Informática do SUS (DATASUS). Sistema de Informações Ambulatoriais do SUS: arquivos de APAC de radioterapia. Brasília, DF; 2026.",
        "Instituto Brasileiro de Geografia e Estatística. Censo Demográfico 2022: Cadastro Nacional de Endereços para Fins Estatísticos (CNEFE). Rio de Janeiro: IBGE; 2023.",
    ]
    for i, r in enumerate(refs, 1):
        st.append(Paragraph(f"{i}. {r}", S["ref"]))

    st.append(Spacer(1, 8))
    st.append(P("<i>Nota de transparência:</i> os resultados deste artigo foram gerados a partir de dados públicos do SIA/SUS, do CNEFE e de bases oficiais de população e território. "
               "As estimativas por serviço, os intervalos de confiança e as análises de sensibilidade estão disponíveis nos materiais suplementares do projeto.", "caption"))
    return st


def main() -> int:
    doc = BaseDocTemplate(str(PDF), pagesize=A4,
                          leftMargin=2.1 * cm, rightMargin=2.1 * cm, topMargin=2.0 * cm, bottomMargin=1.7 * cm,
                          title="Acesso geográfico à radioterapia e a expansão do PER/SUS I",
                          author="Projeto PersusRT", subject="Avaliação quasi-experimental do PER/SUS I")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")
    doc.addPageTemplates([PageTemplate(id="pagina", frames=[frame], onPage=on_page)])
    doc.build(story())
    print("PDF gerado:", PDF)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
