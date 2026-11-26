"""Layout del report di portafoglio (A4 orizzontale). Legge solo `payload`: nessun calcolo di KPI."""

from __future__ import annotations

from typing import Any

from reportlab.graphics.shapes import Drawing, Rect
from reportlab.platypus import (
    CondPageBreak,
    NextPageTemplate,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
)

from reports.render import components as c
from reports.render import styles as st
from reports.render.charts import hbar_chart, outcome_bar, trend_chart
from reports.render.components import ND, P, data_table, empty_state, esc, fmt_dec, fmt_pct, ts
from reports.render.document import RenderContext, make_toc

HEAT_LABEL_W = 180.0
HEAT_CELL_W = 38.0

ATTENTION = {  # chiave -> (simbolo, gravità, testo)
    "red_projects": ("▲", "Alta", "Progetti in stato ROSSO (bloccanti aperti con go-live entro la soglia o passato)"),
    "blocking_open": ("▲", "Alta", "Controlli bloccanti aperti (non conformi + da revisionare)"),
    "debts_overdue": ("▲", "Alta", "Debiti tecnici scaduti"),
    "board_pending": ("◆", "Media", "Escalation al Board in attesa di decisione"),
    "without_next_verification": ("◆", "Media", "Progetti attivi senza prossima verifica pianificata (o scaduta)"),
    "without_golive": ("◆", "Media", "Progetti senza data di go-live pianificata"),
    "without_sessions": ("◆", "Media", "Progetti senza alcuna sessione eseguita"),
}


def _f(value: Any) -> float | None:
    return None if value in (None, "") else float(value)


# ── Copertina e indice ─────────────────────────────────────────────────────


def _perimeter_text(meta: dict[str, Any], p: dict[str, Any]) -> list[str]:
    f = meta["filters"]
    lines = ["Stati: " + (", ".join(c.label(c.PROJECT_STATUS, s) for s in f["statuses"]) or "tutti")]
    lines.append(
        "Uffici: " + (", ".join(o["name"] for o in p["offices"]) if f["offices"] else "tutti")
        + (f" ({len(f['offices'])} selezionati)" if f["offices"] else "")
    )
    lines.append("Architetti: " + (f"{len(f['architects'])} selezionati" if f["architects"] else "tutti"))
    lines.append("Ambiti: " + (", ".join(c.label(c.SCOPE, s) for s in f["scopes"]) if f["scopes"] else "tutti"))
    lines.append("Priorità: " + (", ".join(c.label(c.PRIORITY, s) for s in f["priorities"]) if f["priorities"] else "tutte"))
    return lines


def cover(ctx: RenderContext) -> list[Any]:
    S, meta, p = ctx.styles, ctx.meta, ctx.payload
    rows = [
        ("Data di riferimento", c.fmt_date(meta["as_of"])),
        ("Periodo per trend e carico", f"dal {c.fmt_date(meta['date_from'])} al {c.fmt_date(meta['as_of'])}"),
        ("Perimetro", "\n".join(_perimeter_text(meta, p))),
        ("Progetti nel perimetro", str(p["dashboard"]["cards"]["projects"]["total"])),
        ("Catalogo controlli", ", ".join(v["code"] for v in meta["catalog_versions"]) or ND),
        ("Generato", f"{c.fmt_datetime(meta['generated_at'])} da {(meta.get('generated_by') or {}).get('name') or ND}"),
        ("Appendice A (schede progetto)", "inclusa" if meta["options"].get("include_project_appendix") else "non inclusa"),
        ("Snapshot", f"{ctx.snapshot_id}\nSHA-256 {ctx.payload_sha256}"),
    ]
    table = Table([[P(k.upper(), S["kpi_label"]), P(v, S["cell"])] for k, v in rows], colWidths=[150, 520])
    table.setStyle(
        ts(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, st.GRID),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return [
        Spacer(1, 78),
        P("REPORT DI PORTAFOGLIO", S["kpi_label"]),
        Spacer(1, 4),
        P("Controlli di Aderenza Architetturale", S["cover_title"]),
        P(f"Situazione del portafoglio al {c.fmt_date(meta['as_of'])}", S["cover_sub"]),
        Spacer(1, 26),
        table,
        NextPageTemplate("body"),
        PageBreak(),
    ]


def toc_page(ctx: RenderContext) -> list[Any]:
    S = ctx.styles
    return [c.Heading("Indice", S["h1"], toc=False, outline=False), make_toc(S), PageBreak()]


# ── Sintesi ────────────────────────────────────────────────────────────────


def _messages(p: dict[str, Any], meta: dict[str, Any]) -> list[str]:
    d = p["dashboard"]
    cards, aging = d["cards"], d["aging"]

    cov, blk, risk = cards["coverage"], cards["blocking"], cards["at_risk"]
    out = []
    iaa = cards["iaa_banca"]
    sentence = f"IAA banca {fmt_pct(iaa['value'])}, media semplice di {iaa['projects_with_iaa']} progetti"
    sentence += f" (ponderato {fmt_pct(cards['iaa_weighted_banca'])}; pooled {fmt_pct(iaa['pooled'])})."
    if iaa["delta_pp"] is not None:
        sentence += f" Variazione negli ultimi 30 giorni: {c.fmt_pp(iaa['delta_pp'])} punti percentuali."
    out.append(sentence)
    if blk["total"]:
        out.append(
            f"{blk['total']} controlli bloccanti aperti ({blk['non_conformi']} non conformi + {blk['da_revisionare']} da revisionare) "
            f"su {blk['projects']} progetti."
        )
    else:
        out.append("Nessun controllo bloccante aperto.")
    out.append(f"{risk['without_golive']}/{risk['projects']} progetti senza go-live pianificato (stato ARANCIONE, mai ROSSO per questo motivo).")
    out.append(
        f"{risk['red']} progetti in stato ROSSO, {risk['orange']} ARANCIONE, {risk['green']} VERDE."
        if risk["projects"]
        else "Nessun progetto nel perimetro."
    )
    if cov["total"]:
        out.append(
            f"Copertura verifiche {fmt_pct(cov['pct'])}: {cov['covered']}/{cov['total']} progetti attivi con una sessione eseguita negli ultimi "
            f"{meta['kpi_params']['coverage_days']} giorni; {len(cov['without_next_verification'])} senza prossima verifica pianificata."
        )
    if aging["episodes"]:
        out.append(
            f"Anzianità delle non conformità: {aging['open']} episodi aperti su {aging['episodes']}, media {fmt_dec(aging['mean_days'])} giorni, "
            f"mediana {fmt_dec(aging['median_days'])} giorni."
        )
    top = next((x for x in d["critical_controls"] if x["critical"]), None)
    if top:
        out.append(f"Controllo più critico: {top['code']} ({top['title']}), {top['critical']}/{top['applicable']} aperti ({top['non_conformi']} NC + {top['da_revisionare']} DR).")
    debts = cards["debts"]
    out.append(f"Debiti tecnici aperti: {debts['open']} ({debts['overdue']} scaduti). Escalation al Board in attesa: {d['debts_board']['board']['IN_ATTESA']}.")
    return out


def summary(ctx: RenderContext) -> list[Any]:
    S, meta, p = ctx.styles, ctx.meta, ctx.payload
    d = p["dashboard"]
    cards = d["cards"]
    iaa, blk, risk, cov, debts = cards["iaa_banca"], cards["blocking"], cards["at_risk"], cards["coverage"], cards["debts"]
    flows = d["debts_board"]
    tiles = [
        {"label": "IAA banca", "value": fmt_pct(iaa["value"]), "note": f"Media di {iaa['projects_with_iaa']} progetti · Δ 30 gg {c.fmt_pp(iaa['delta_pp'])} pp"},
        {"label": "IAA ponderato", "value": fmt_pct(cards["iaa_weighted_banca"]), "note": f"Pesi: bloccante {meta['kpi_params']['weight_blocking']}, non bloccante {meta['kpi_params']['weight_non_blocking']}"},
        {"label": "Completezza valutazione", "value": fmt_pct(cards["completeness_banca"]), "note": "Quota di esiti diversi da «Da revisionare»"},
        {"label": "Copertura verifiche", "value": fmt_pct(cov["pct"]), "note": f"{cov['covered']}/{cov['total']} progetti attivi negli ultimi {meta['kpi_params']['coverage_days']} gg"},
        {"label": "Bloccanti aperti", "value": str(blk["total"]), "accent": st.NC_INK if blk["total"] else st.OK_INK, "note": f"✗ {blk['non_conformi']} NC + ○ {blk['da_revisionare']} DR su {blk['projects']} progetti"},
        {"label": "Progetti ROSSI", "value": f"{risk['red']}/{risk['projects']}", "accent": st.NC_INK if risk["red"] else st.DR_INK, "note": f"◆ {risk['orange']} ARANCIONE · ● {risk['green']} VERDE · {risk['without_golive']}/{risk['projects']} senza go-live"},
        {"label": "Debiti tecnici aperti", "value": str(debts["open"]), "note": f"{debts['overdue']} scaduti · {flows['created']} creati e {flows['closed']} chiusi nel periodo"},
        {"label": "Board in attesa", "value": str(flows["board"]["IN_ATTESA"]), "note": f"{flows['board']['APPROVATA_DEROGA']} deroghe approvate · {flows['board']['RESPINTA']} respinte"},
    ]
    story: list[Any] = [c.section(S, "Sintesi")]
    banner = c.historical_banner(S, meta)
    if banner:
        story += [banner, c.gap(8)]
    story += [c.kpi_tiles(S, tiles, 4), c.Spacer(1, 2), P("Messaggi di sintesi", S["h3"])]
    story += [Paragraph(f"•&nbsp;&nbsp;{esc(m)}", S["body"]) for m in _messages(p, meta)]
    story += [
        c.gap(6),
        P(
            f"Progetti nel perimetro: {cards['projects']['total']} (di cui {cards['projects']['without_sessions']} senza sessioni eseguite). "
            f"Valori calcolati alla data di riferimento {c.fmt_date(meta['as_of'])}; le sessioni pianificate non contano mai (R1).",
            S["caption"],
        ),
        PageBreak(),
    ]
    return story


# ── Trend ──────────────────────────────────────────────────────────────────


def trend(ctx: RenderContext) -> list[Any]:
    S, meta, d = ctx.styles, ctx.meta, ctx.payload["dashboard"]
    points = [t for t in d["trend"] if t["projects"] > 0]
    story: list[Any] = [c.section(S, "Andamento dell'IAA")]
    if not points:
        return [*story, empty_state(S, "Nessun progetto con sessioni eseguite nel periodo: il trend non è disponibile."), PageBreak()]
    series = {s: [{"date": t["date"], "iaa": t["scopes"].get(s)} for t in points] for s in ("ADERENZA", "DOCUMENTALE", "PRESIDIO", "RESILIENZA")}
    story += [
        P(
            f"IAA banca alle date del periodo ({c.fmt_date(meta['date_from'])} – {c.fmt_date(meta['as_of'])}), con il dettaglio per ambito. "
            "Ogni punto considera solo i progetti già avviati a quella data, per questo il numero di progetti cresce nel tempo.",
            S["caption"],
        ),
        c.gap(4),
        trend_chart(points, st.USABLE_W, 215, series=series),
        c.gap(6),
    ]
    rows = [
        [c.fmt_date(t["date"]), str(t["projects"]), fmt_pct(t["iaa"])] + [fmt_pct(t["scopes"].get(s)) for s in ("ADERENZA", "DOCUMENTALE", "PRESIDIO", "RESILIENZA")]
        for t in points
    ]
    story.append(
        data_table(S, ["Data", "Progetti avviati", "IAA banca", "Aderenza", "Documentale", "Presidio", "Resilienza"], rows, [3, 3, 3, 3, 3, 3, 3], aligns=["l", "r", "r", "r", "r", "r", "r"])
    )
    skipped = len(d["trend"]) - len(points)
    if skipped:
        story.append(P(f"{skipped} date iniziali senza progetti avviati non sono mostrate. «n.d.» = nessun controllo applicabile nell'ambito.", S["caption"]))
    story.append(PageBreak())
    return story


# ── Uffici e ambiti ────────────────────────────────────────────────────────


def offices(ctx: RenderContext) -> list[Any]:
    S, p = ctx.styles, ctx.payload
    rows_src = p["offices"]
    story: list[Any] = [c.section(S, "Uffici e ambiti")]
    if not rows_src:
        return [*story, empty_state(S, "Nessun ufficio con progetti valutati nel perimetro."), PageBreak()]
    items = [(o["name"], _f(o["iaa"]), fmt_pct(o["iaa"])) for o in sorted(rows_src, key=lambda o: o["name"])]
    story += [P("IAA medio per Ufficio Change", S["h3"]), hbar_chart(items, st.USABLE_W, row_h=21)]
    story.append(c.gap(6))
    table_rows = [
        [o["name"], str(o["projects"]), fmt_pct(o["iaa"]), str(o["blocking"]["total"]), str(o["blocking"]["non_conformi"]), str(o["blocking"]["da_revisionare"])]
        for o in sorted(rows_src, key=lambda o: o["name"])
    ]
    story.append(
        data_table(S, ["Ufficio Change", "Progetti", "IAA medio", "Bloccanti aperti", "di cui ✗ NC", "di cui ○ DR"], table_rows, [8, 2, 2.5, 3, 2.5, 2.5], aligns=["l", "r", "r", "r", "r", "r"])
    )
    scope_items = [(c.label(c.SCOPE, k), _f(v), fmt_pct(v)) for k, v in p["dashboard"]["by_scope"].items()]
    story += [c.gap(10), P("IAA banca per ambito", S["h3"]), hbar_chart(scope_items, st.USABLE_W, row_h=21, color=st.BLUE), PageBreak()]
    return story


# ── Ranking ────────────────────────────────────────────────────────────────


def ranking(ctx: RenderContext) -> list[Any]:
    S, d = ctx.styles, ctx.payload["dashboard"]
    story: list[Any] = [c.section(S, "Classifica dei progetti")]
    rows_src = d["ranking"]
    if not rows_src:
        return [*story, empty_state(S, "Nessun progetto nel perimetro selezionato."), PageBreak()]
    story.append(P("Ordinati dall'IAA più basso; i progetti senza IAA (n.d.) sono in fondo. Readiness: ▲ ROSSO · ◆ ARANCIONE · ● VERDE.", S["caption"]))
    story.append(c.gap(4))
    rows = []
    for i, r in enumerate(rows_src, start=1):
        blk = f"{r['blocking_open']}" + (f"\n✗ {r['blocking_non_conformi']} · ○ {r['blocking_open'] - r['blocking_non_conformi']}" if r["blocking_open"] else "")
        nxt = c.label(c.NEXT_STATE, r["next_state"]) + (f"\n{c.fmt_date(r['next_date'])}" if r["next_date"] else "")
        rows.append(
            [
                str(i), r["code"], r["name"], r["office"] or ND, c.label(c.PROJECT_STATUS, r["status"]), fmt_pct(r["iaa"]), fmt_pct(r["iaa_weighted"]),
                fmt_pct(r["completeness"]), blk, P(c.readiness_markup(r["readiness"]["state"]), S["cell"], raw=True), c.fmt_date(r["last_date"]), nxt, c.fmt_date(r["golive"]),
            ]
        )
    story.append(
        data_table(
            S, ["#", "Codice", "Progetto", "Ufficio", "Stato", "IAA", "IAA pond.", "Compl.", "Bloccanti aperti", "Readiness", "Ultima verifica", "Prossima verifica", "Go-live"],
            rows, [1.4, 5.6, 7.8, 5.6, 3.2, 3.4, 3.4, 3.4, 4.4, 5, 4.2, 4.8, 4.6],
            aligns=["r", "l", "l", "l", "l", "r", "r", "r", "c", "l", "l", "l", "l"],
        )
    )
    note = "Prossima verifica e go-live sono lo stato di pianificazione disponibile; «Mancante» = nessuna verifica pianificata nel futuro (R3)."
    story += [c.gap(4), P(note, S["caption"]), PageBreak()]
    return story


# ── Heatmap ────────────────────────────────────────────────────────────────


def heatmap(ctx: RenderContext) -> list[Any]:
    S, d = ctx.styles, ctx.payload["dashboard"]
    heat = d["heatmap"]
    story: list[Any] = [c.section(S, "Mappa degli esiti: controlli per progetto")]
    if not heat["projects"] or not heat["controls"]:
        return [*story, empty_state(S, "Nessun esito da mostrare: nessun progetto del perimetro ha sessioni eseguite."), PageBreak()]
    names = {r["code"]: r["name"] for r in d["ranking"]}
    prio = {x["code"]: x["priority"] for x in d["critical_controls"]}
    story += [c.legend_outcomes(S), P("Colonne: B = controllo bloccante, nb = non bloccante. Ultimo esito eseguito alla data di riferimento.", S["caption"]), c.gap(5)]
    per_block = max(int((st.USABLE_W - HEAT_LABEL_W) // HEAT_CELL_W), 1)
    codes = heat["controls"]
    blocks = [codes[i : i + per_block] for i in range(0, len(codes), per_block)]
    for bi, block in enumerate(blocks):
        if len(blocks) > 1:
            story.append(P(f"Controlli {bi * per_block + 1}–{bi * per_block + len(block)} di {len(codes)}", S["h3"]))
        header = [P("Progetto", S["head"])] + [
            P(f"{x}<br/>{'B' if prio.get(x) == 'BLOCCANTE' else 'nb'}", S["head_c"], raw=True) for x in block
        ]
        data = [header]
        fills = []
        for r, code in enumerate(heat["projects"], start=1):
            row: list[Any] = [P(f"<b>{esc(code)}</b>  {esc(names.get(code, ''))}", S["cell"], raw=True)]
            for col, x in enumerate(block, start=1):
                outcome = heat["cells"].get(code, {}).get(x)
                if outcome is None:
                    row.append("")
                    continue
                symbol, _n, short, fill, ink = st.OUTCOMES[outcome]
                row.append(P(f'<font color="{st.hexs(ink)}">{symbol}<br/>{esc(short)}</font>', S["cell_c"], raw=True))
                fills.append(("BACKGROUND", (col, r), (col, r), fill))
            data.append(row)
        table = Table(data, colWidths=[HEAT_LABEL_W] + [HEAT_CELL_W] * len(block), repeatRows=1, splitByRow=1)
        table.setStyle(
            ts(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), st.NAVY),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("GRID", (0, 0), (-1, -1), 0.4, st.WHITE),
                    ("BOX", (0, 0), (-1, -1), 0.5, st.GRID),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("BACKGROUND", (0, 1), (0, -1), st.ZEBRA),
                    *fills,
                ]
            )
        )
        story += [table, c.gap(8)]
    story.append(PageBreak())
    return story


# ── Controlli critici ──────────────────────────────────────────────────────


def _mini_bar(pct: float | None, width: float = 70, height: float = 8) -> Drawing:
    d = Drawing(width, height)
    d.add(Rect(0, 0, width, height, fillColor=st.ZEBRA, strokeColor=st.GRID, strokeWidth=0.4))
    if pct:
        d.add(Rect(0, 0, max(width * pct / 100, 0.8), height, fillColor=st.NC_INK, strokeColor=None, strokeWidth=0))
    return d


def critical(ctx: RenderContext) -> list[Any]:
    S, d = ctx.styles, ctx.payload["dashboard"]
    story: list[Any] = [c.section(S, "Controlli critici")]
    items = d["critical_controls"]
    if not items:
        return [*story, empty_state(S, "Nessun controllo valutato nel perimetro."), PageBreak()]
    story += [
        P(
            "Criticità = (non conformi + da revisionare) / progetti con il controllo applicabile. I «non applicabili» sono esclusi dal denominatore e mostrati a parte.",
            S["caption"],
        ),
        c.gap(4),
    ]
    rows = []
    for x in items:
        rows.append(
            [
                P(f"<b>{esc(x['code'])}</b>  {esc(x['title'])}", S["cell"], raw=True), c.label(c.SCOPE, x["scope"]), c.label(c.PRIORITY, x["priority"]),
                f"{x['critical']}/{x['applicable']}", fmt_pct(x["critical_pct"]), _mini_bar(_f(x["critical_pct"])), str(x["non_conformi"]), str(x["da_revisionare"]), str(x["not_applicable"]),
            ]
        )
    story.append(
        data_table(
            S, ["Controllo", "Ambito", "Priorità", "Aperti / applicabili", "Criticità", "", "✗ NC", "○ DR", "– N.A."], rows, [17, 4.2, 4.2, 3.6, 3, 5.5, 2, 2, 2],
            aligns=["l", "l", "l", "r", "r", "l", "r", "r", "r"],
        )
    )
    story.append(PageBreak())
    return story


# ── Punti d'attenzione ─────────────────────────────────────────────────────


def attention(ctx: RenderContext) -> list[Any]:
    S, meta, p = ctx.styles, ctx.meta, ctx.payload
    d = p["dashboard"]
    story: list[Any] = [c.section(S, "Punti d'attenzione")]
    items = p["attention"]
    if not items:
        story.append(empty_state(S, "Nessun punto d'attenzione: nessun bloccante aperto, debito scaduto, escalation in attesa o progetto senza pianificazione."))
    rows = []
    for a in items:
        symbol, severity, text = ATTENTION.get(a["key"], ("◆", "Media", a["key"]))
        rows.append([f"{symbol} {severity}", f"{text}: {a['count']}", ", ".join(a["projects"])])
    if rows:
        story.append(data_table(S, ["Gravità", "Segnalazione", "Progetti interessati"], rows, [2.6, 9, 14], aligns=["l", "l", "l"]))
    if meta.get("historical"):
        story += [c.gap(4), P("Prossima verifica e Board: stato disponibile alla generazione (report storico).", S["caption"])]

    story += [P("Bloccanti aperti per progetto", S["h2"])]
    grouped: dict[str, dict[str, Any]] = {}
    for b in d["blocking_detail"]:
        g = grouped.setdefault(b["project"], {"name": b["name"], "nc": [], "dr": []})
        (g["nc"] if b["outcome"] == "NON_CONFORME" else g["dr"]).append(b["code"])
    if grouped:
        rows = [
            [code, g["name"], str(len(g["nc"]) + len(g["dr"])), str(len(g["nc"])), str(len(g["dr"])), ", ".join([f"✗ {x}" for x in g["nc"]] + [f"○ {x}" for x in g["dr"]])]
            for code, g in sorted(grouped.items())
        ]
        story.append(data_table(S, ["Codice", "Progetto", "Totale", "✗ NC", "○ DR", "Controlli"], rows, [4, 9, 2, 1.8, 1.8, 14], aligns=["l", "l", "r", "r", "r", "l"]))
    else:
        story.append(empty_state(S, "Nessun controllo bloccante aperto."))

    story += [CondPageBreak(120), P("Debiti tecnici aperti", S["h2"])]
    if p["debts_open"]:
        rows = []
        for x in p["debts_open"]:
            state = "▲ Scaduto" if x["overdue"] else ("◆ Senza scadenza" if not x["due_date"] else "● In corso")
            rows.append([x["project"], x["control"], x["external_id"] or ND, x["owner"] or ND, c.fmt_date(x["due_date"]), state, x["description"] or ND])
        story.append(data_table(S, ["Progetto", "Controllo", "ID", "Responsabile", "Scadenza", "Stato", "Descrizione"], rows, [4, 2.2, 2.6, 4, 3, 3.4, 14]))
    else:
        story.append(empty_state(S, "Nessun debito tecnico aperto alla data di riferimento."))

    story += [CondPageBreak(120), P("Escalation al Board in attesa", S["h2"])]
    if p["board_pending"]:
        rows = [[x["project"], x["name"], x["control"], c.fmt_date(x["since"])] for x in p["board_pending"]]
        story.append(data_table(S, ["Progetto", "Nome", "Controllo", "In attesa dal"], rows, [4, 12, 3, 3], total=560))
    else:
        story.append(empty_state(S, "Nessuna escalation al Board in attesa di decisione."))
    story.append(P("Lo stato del Board è quello corrente alla generazione (lo storico delle decisioni non è ricostruibile).", S["caption"]))

    aging = d["aging"]
    story += [CondPageBreak(140), P("Anzianità delle non conformità (aging)", S["h2"])]
    if aging["episodes"]:
        story.append(
            P(
                f"{aging['episodes']} episodi ({aging['open']} aperti, {aging['closed']} chiusi). Media {fmt_dec(aging['mean_days'])} giorni, mediana {fmt_dec(aging['median_days'])} giorni. "
                "Un episodio nasce da un controllo non conforme e si chiude alla prima sessione successiva conforme o non applicabile; «Da revisionare» non lo apre né lo chiude.",
                S["body"],
            )
        )
        rows = [[e["project"], e["control"], c.fmt_date(e["start"]), str(e["days"])] for e in aging["open_list"]]
        if rows:
            story += [c.gap(4), data_table(S, ["Progetto", "Controllo", "Aperto dal", "Giorni"], rows, [4, 3, 3, 2], aligns=["l", "l", "l", "r"], total=420)]
    else:
        story.append(empty_state(S, "Nessun episodio di non conformità nel periodo."))
    return story


# ── Team ───────────────────────────────────────────────────────────────────


def team(ctx: RenderContext) -> list[Any]:
    S, p = ctx.styles, ctx.payload
    t = p["team"]
    story: list[Any] = [CondPageBreak(190), c.gap(10), c.section(S, "Team: carico e presidio")]
    story.append(
        c.banner(
            S,
            "Questa sezione descrive il carico e il presidio, non è una valutazione delle persone: riporta solo conteggi di sessioni eseguite e progetti, "
            "in ordine alfabetico, senza graduatorie né indicatori di qualità.",
            title="Carico/presidio, non valutazione",
        )
    )
    story.append(c.gap(6))
    if t["members"]:
        rows = [[m["name"], str(m["sessions"]), str(m["projects"]), str(m["owned"])] for m in t["members"]]
        story.append(
            data_table(
                S, ["Persona", f"Sessioni eseguite ({c.fmt_date(t['from'])} – {c.fmt_date(t['to'])})", "Progetti interessati dalle sessioni", "Progetti attivi presidiati"],
                rows, [8, 6, 6, 5], aligns=["l", "r", "r", "r"],
            )
        )
        story.append(P("Progetti presidiati = progetti ATTIVI di cui la persona è referente (owner) alla data di riferimento.", S["caption"]))
    else:
        story.append(empty_state(S, "Nessuna sessione eseguita e nessun progetto presidiato nel periodo."))
    return story


# ── Appendici ──────────────────────────────────────────────────────────────


def appendix_a(ctx: RenderContext) -> list[Any]:
    S, meta, p = ctx.styles, ctx.meta, ctx.payload
    if not meta["options"].get("include_project_appendix"):
        return []
    story: list[Any] = [PageBreak(), c.section(S, "Appendice A — Schede sintetiche dei progetti")]
    projects = p["projects"]
    if not projects:
        return [*story, empty_state(S, "Nessun progetto nel perimetro selezionato.")]
    story.append(P(f"Una scheda per progetto ({len(projects)}), in ordine di codice. Valori alla data di riferimento {c.fmt_date(meta['as_of'])}; per il dettaglio completo si veda la scheda progetto.", S["caption"]))
    for i, pr in enumerate(projects):
        if i:
            story.append(PageBreak())
        story += _project_sheet(S, pr, meta, first=i == 0)
    return story


def _project_sheet(S: dict[str, Any], pr: dict[str, Any], meta: dict[str, Any], *, first: bool) -> list[Any]:
    story: list[Any] = [c.Heading(f"{pr['code']} · {pr['name']}", S["h2"], level=1, toc=False)]
    info = [
        ("Stato", c.label(c.PROJECT_STATUS, pr["status"])), ("Ufficio", pr["office"] or ND), ("Architetto", pr["architect"] or ND), ("PM", pr["pm"] or ND),
        ("Go-live", c.fmt_date(pr["golive"], "non pianificato")), ("Ultima verifica", c.fmt_date(pr["last_date"], "nessuna")),
        ("Prossima verifica", c.label(c.NEXT_STATE, pr["next_state"]) + (f" · {c.fmt_date(pr['next_date'])}" if pr["next_date"] else "")),
        ("Sessioni eseguite", str(pr["ricicli"])),
    ]
    cells = [[P(k.upper(), S["kpi_label"]) for k, _ in info], [P(v, S["cell_b"]) for _, v in info]]
    t = Table(cells, colWidths=[st.USABLE_W / len(info)] * len(info))
    t.setStyle(ts([("LINEBELOW", (0, -1), (-1, -1), 0.4, st.GRID), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    b = pr["blocking"]
    tiles = [
        {"label": "IAA", "value": fmt_pct(pr["iaa"]), "note": "Ultima sessione eseguita"},
        {"label": "IAA ponderato", "value": fmt_pct(pr["iaa_weighted"]), "note": f"Pesi {meta['kpi_params']['weight_blocking']}/{meta['kpi_params']['weight_non_blocking']}"},
        {"label": "Completezza", "value": fmt_pct(pr["completeness"]), "note": "Esiti ≠ «Da revisionare»"},
        {"label": "Bloccanti aperti", "value": str(b["total"]), "accent": st.NC_INK if b["total"] else st.OK_INK, "note": f"✗ {b['non_conformi']} NC + ○ {b['da_revisionare']} DR"},
    ]
    reasons = "; ".join(pr["readiness"]["reasons"]) or "nessun motivo di attenzione"
    story += [c.gap(4), t, c.gap(8), c.kpi_tiles(S, tiles, 4), P(f"{c.readiness_markup(pr['readiness']['state'])} — {esc(reasons)}", S["body"], raw=True), c.gap(8)]
    story += [P("Esiti dell'ultima sessione", S["h3"]), outcome_bar(pr["counts"], 420, 16), c.gap(3), c.legend_outcomes(S), c.gap(6)]
    series = [{"date": s["date"], "iaa": s["iaa"]} for s in pr["series"]]
    left = trend_chart(series, 400, 130, legend=False)
    marks = {"BLOCCANTE": [], "NON_BLOCCANTE": []}
    for o in pr["open_controls"]:
        symbol = st.OUTCOMES[o["outcome"]][0]
        marks[o["priority"]].append(f"{symbol} {o['code']} ({st.OUTCOMES[o['outcome']][2]})")
    right: Any = data_table(
        S, ["Priorità", "Controlli aperti (✗ NC · ○ DR)"],
        [["Bloccanti", ", ".join(marks["BLOCCANTE"]) or "nessuno"], ["Non bloccanti", ", ".join(marks["NON_BLOCCANTE"]) or "nessuno"]],
        [2.4, 8], total=350, zebra=False,
    )
    layout = Table([[[P("Andamento dell'IAA per sessione", S["h3"]), left], [P("Controlli aperti", S["h3"]), right]]], colWidths=[410, 360])
    layout.setStyle(ts([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story += [P(f"Debiti tecnici aperti: {pr['debts_open']} · Escalation al Board in attesa: {pr['board_pending']}.", S["body"]), c.gap(4), layout]
    return story


def appendix_b(ctx: RenderContext) -> list[Any]:
    S, p = ctx.styles, ctx.payload
    story: list[Any] = [PageBreak(), c.section(S, "Appendice B — Catalogo dei controlli")]
    if not p["catalogue"]:
        return [*story, empty_state(S, "Catalogo non disponibile nello snapshot.")]
    for cat in p["catalogue"]:
        story.append(P(f"Catalogo {cat['version']} ({c.label({'PUBLISHED': 'pubblicato', 'DRAFT': 'bozza', 'RETIRED': 'ritirato'}, cat['status'])})", S["h3"]))
        rows = [
            [x["code"], x["title"], c.label(c.SCOPE, x["scope"]), c.label(c.PRIORITY, x["priority"]), "Sì" if x["evidence_required"] else "No", x["procedure_ref"] or ND, x["full_text"]]
            for x in cat["controls"]
        ]
        story.append(data_table(S, ["Codice", "Titolo", "Ambito", "Priorità", "Evidenza", "Procedura", "Testo del controllo"], rows, [2.2, 7, 3.2, 3.2, 2.2, 2.6, 19], bold_first=True))
        story.append(c.gap(8))
    return story


def appendix_c(ctx: RenderContext) -> list[Any]:
    S, meta = ctx.styles, ctx.meta
    k = meta["kpi_params"]
    story: list[Any] = [PageBreak(), c.section(S, "Appendice C — Metodologia, parametri e note")]
    story.append(P("Parametri KPI applicati", S["h3"]))
    story.append(
        data_table(
            S, ["Parametro", "Valore", "Uso"],
            [
                ["Peso controlli bloccanti", str(k["weight_blocking"]), "IAA ponderato"],
                ["Peso controlli non bloccanti", str(k["weight_non_blocking"]), "IAA ponderato"],
                ["Soglia readiness go-live", f"{k['readiness_days']} giorni", "ROSSO se ci sono bloccanti aperti e il go-live cade entro la soglia o è passato"],
                ["Finestra di copertura", f"{k['coverage_days']} giorni", "Progetti attivi con una sessione eseguita nella finestra"],
            ],
            [5, 2.5, 14],
        )
    )
    definitions = [
        ("IAA", "Indice di Aderenza Architetturale = controlli Conformi / (controlli − Non applicabili), sull'ultima sessione eseguita con data ≤ data di riferimento. Le sessioni pianificate non contano mai (R1). «Da revisionare» e «Non conforme» valgono come non conformi."),
        ("IAA banca", "Media semplice degli IAA di progetto. L'IAA «pooled» (conformi totali / applicabili totali) è mostrato solo come confronto. L'IAA ponderato usa i pesi bloccante/non bloccante."),
        ("Completezza", "Quota di controlli con esito diverso da «Da revisionare»: distingue i progetti non ancora valutati da quelli davvero non conformi."),
        ("Bloccanti aperti", "Controlli di priorità Bloccante con esito Non conforme o Da revisionare; i due casi sono sempre mostrati separati."),
        ("Aging", "Anzianità dei soli episodi di non conformità: nasce da un esito Non conforme e si chiude alla prima sessione successiva Conforme o Non applicabile; l'episodio aperto dura fino alla data di riferimento."),
        ("Controlli critici", "(Non conformi + Da revisionare) / progetti in cui il controllo è applicabile; i Non applicabili sono esclusi e indicati a parte."),
        ("Copertura", f"Progetti ATTIVI con una sessione eseguita negli ultimi {k['coverage_days']} giorni / progetti ATTIVI."),
        ("Readiness go-live", "▲ ROSSO: bloccanti aperti con go-live entro la soglia o passato. ◆ ARANCIONE: go-live mancante, bloccanti aperti oltre la soglia, non bloccanti aperti senza debito, prossima verifica mancante o scaduta, nessuna sessione. ● VERDE: nessuna di queste condizioni. Il go-live mancante non produce mai ROSSO."),
    ]
    story += [c.gap(6), P("Definizioni", S["h3"])] + [Paragraph(f"<b>{esc(a)}.</b> {esc(b)}", S["small"]) for a, b in definitions]
    notes = [
        "Tutti i valori sono letti dallo snapshot immutabile del report; il PDF non ricalcola alcun indicatore.",
        "Debiti tecnici, aging e sessioni sono riferiti alla data di riferimento. Prossima verifica e decisioni del Board riflettono lo stato corrente alla generazione (lo storico non è ricostruibile).",
        "La sezione Team riporta carico e presidio, non una valutazione delle persone.",
        "«n.d.» indica un dato non disponibile o non calcolabile (ad esempio nessun controllo applicabile).",
    ]
    if meta.get("historical"):
        notes.insert(1, f"Report storico: riferito al {c.fmt_date(meta['as_of'])} e generato il {c.fmt_datetime(meta['generated_at'])}.")
    if not meta["options"].get("include_project_appendix"):
        notes.append("L'Appendice A (schede sintetiche dei progetti) non è stata inclusa per scelta di generazione.")
    story += [c.gap(6), P("Note", S["h3"])] + [Paragraph(f"•&nbsp;&nbsp;{esc(n)}", S["small"]) for n in notes]
    story += [
        c.gap(6),
        P("Integrità e tracciabilità", S["h3"]),
        data_table(
            S, ["Elemento", "Valore"],
            [
                ["Snapshot", ctx.snapshot_id], ["SHA-256 del payload", ctx.payload_sha256],
                ["Versione schema / generatore", f"{meta['schema_version']} / {meta['generator_version']}"],
            ],
            [5, 20], zebra=False,
        ),
    ]
    return story


def build_story(ctx: RenderContext) -> list[Any]:
    return [
        *cover(ctx),
        *toc_page(ctx),
        *summary(ctx),
        *trend(ctx),
        *offices(ctx),
        *ranking(ctx),
        *heatmap(ctx),
        *critical(ctx),
        *attention(ctx),
        *team(ctx),
        *appendix_a(ctx),
        *appendix_b(ctx),
        *appendix_c(ctx),
    ]
