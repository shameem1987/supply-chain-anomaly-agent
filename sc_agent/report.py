from __future__ import annotations

from datetime import timedelta
from html import escape

from .data import Dataset


def to_markdown(run: dict) -> str:
    m, t = run["meta"], run["totals"]
    L = ["# Supply-chain anomaly report", "", f"**Period:** {m['date_start']} to {m['date_end']}  ",
         f"**Rows analysed:** demand {m['rows']['demand']}, inventory {m['rows']['inventory']}, shipments {m['rows']['shipments']}", "",
         "## Executive summary", "", run["executive_summary"], ""]
    if run["incidents"]:
        L += ["## Incidents (root cause + downstream effects)", ""]
        for i in run["incidents"]:
            L.append(f"- **{i['root_id']}** ({i['root_type']}): {i['root_summary']} Downstream: {', '.join(i['child_ids'])}. "
                     f"Combined value at risk: {i['combined_value_at_risk']:,.0f}.")
        L.append("")
    L += ["## Findings", "", "| ID | Type | Severity | Entity | Window | Value at risk |", "|---|---|---|---|---|---|"]
    for f in run["findings"]:
        a = f["anomaly"]
        ent = ", ".join(f"{k}={v}" for k, v in a["entity"].items())
        L.append(f"| {a['id']} | {a['type']} | {a['severity']} | {ent} | {a['start']} to {a['end']} | {a['impact_value']:,.0f} |")
    L.append("")
    for f in run["findings"]:
        a = f["anomaly"]
        L += [f"### {a['id']}: {a['type'].replace('_', ' ')} ({a['severity']})", "", f["narrative"], ""]
        if f["parent"]:
            L += [f"*Suspected root cause: {f['parent']}*", ""]
        L += ["**Evidence gathered by the agent:**", ""] + [f"- {x}" for x in f["facts"]] + [""]
        if f["actions"]:
            L += ["**Proposed actions (require human decision):**", ""]
            L += [f"- `{x['id']}` {x['type']} {x['params']} - {x['rationale']} (risk: {x['risk']})" for x in f["actions"]] + [""]
    if run["uninvestigated"]:
        L += [f"*{len(run['uninvestigated'])} lower-ranked anomalies were detected but not investigated (limit: max_investigated).*", ""]
    if run["data_quality"]:
        L += ["## Data quality notes", ""] + [f"- {x}" for x in run["data_quality"]] + [""]
    L += ["## Method and limits", "",
          "- Detectors are statistical (robust z-scores, reconciliation, windowed lateness tests). Thresholds are in `config.py`.",
          "- Confidence scores are ordinal heuristics, not probabilities.",
          "- Value at risk is an estimate from average unit cost; overlapping findings can double count.",
          "- The agent proposes actions only. Nothing is executed without human approval."]
    return "\n".join(L) + "\n"


def _spark(points: list[float], lo: int, hi: int, w: int = 260, h: int = 46) -> str:
    if len(points) < 2:
        return ""
    mn, mx = min(points), max(points)
    rng = (mx - mn) or 1
    xs = [i * (w - 4) / (len(points) - 1) + 2 for i in range(len(points))]
    ys = [h - 4 - (v - mn) / rng * (h - 8) for v in points]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    band = f'<rect x="{xs[lo]:.1f}" y="0" width="{max(xs[hi] - xs[lo], 3):.1f}" height="{h}" fill="var(--warn)" opacity=".25"/>' if 0 <= lo <= hi < len(points) else ""
    return f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="trend">{band}<polyline fill="none" stroke="var(--accent)" stroke-width="1.6" points="{line}"/></svg>'


def _series_for(ds: Dataset, a: dict):
    from datetime import date
    e, s, en = a["entity"], date.fromisoformat(a["start"]), date.fromisoformat(a["end"])
    if "region" in e:
        ser = ds.demand_series.get((e["sku"], e["region"]), [])
    elif "warehouse" in e:
        ser = ds.inv_series.get((e["sku"], e["warehouse"]), [])
    else:
        return None
    w = [(d, v) for d, v in ser if s - timedelta(days=28) <= d <= en + timedelta(days=7)]
    if len(w) < 3:
        return None
    idx = lambda day: next((i for i, (d, _) in enumerate(w) if d >= day), len(w) - 1)
    return [v for _, v in w], idx(s), min(idx(en), len(w) - 1)


def to_html(run: dict, ds: Dataset | None = None) -> str:
    e = escape
    m, t = run["meta"], run["totals"]
    rows = []
    cards = []
    for f in run["findings"]:
        a = f["anomaly"]
        ent = ", ".join(f"{k}={v}" for k, v in a["entity"].items())
        rows.append(f"<tr><td>{e(a['id'])}</td><td>{e(a['type'])}</td><td><span class='sev {a['severity']}'>{a['severity']}</span></td>"
                    f"<td>{e(ent)}</td><td>{a['start']} → {a['end']}</td><td class='num'>{a['impact_value']:,.0f}</td></tr>")
        sp = ""
        if ds is not None:
            s = _series_for(ds, a)
            sp = _spark(*s) if s else ""
        acts = "".join(f"<li><code>{e(x['id'])}</code> <b>{e(x['type'])}</b> {e(str(x['params']))}<br><small>{e(x['rationale'])} · risk {x['risk']}</small></li>" for x in f["actions"])
        facts = "".join(f"<li>{e(x)}</li>" for x in f["facts"])
        parent = f"<p class='muted'>Suspected root cause: {e(f['parent'])}</p>" if f["parent"] else ""
        cards.append(f"<section class='card'><h3>{e(a['id'])} · {e(a['type'].replace('_', ' '))} <span class='sev {a['severity']}'>{a['severity']}</span></h3>"
                     f"<p>{e(f['narrative'])}</p>{parent}{sp}<details><summary>Evidence gathered by the agent</summary><ul>{facts}</ul></details>"
                     f"<h4>Proposed actions</h4><ul>{acts or '<li>None</li>'}</ul></section>")
    inc = "".join(f"<li><b>{e(i['root_id'])}</b> {e(i['root_summary'])} Downstream: {e(', '.join(i['child_ids']))}. Combined value at risk {i['combined_value_at_risk']:,.0f}.</li>" for i in run["incidents"])
    dq = "".join(f"<li>{e(x)}</li>" for x in run["data_quality"]) or "<li>No issues found.</li>"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Supply-chain anomaly report</title><style>
:root{{--bg:#fff;--fg:#1a1f2b;--muted:#5b6475;--card:#f5f7fa;--line:#dfe3ea;--accent:#1f6feb;--warn:#d29922;--high:#cf222e;--med:#bf8700;--low:#57606a}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{--bg:#0f141b;--fg:#e6e9ef;--muted:#9aa4b5;--card:#171e28;--line:#2a3442;--accent:#58a6ff;--warn:#d29922;--high:#ff7b72;--med:#e3b341;--low:#8b949e}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif}}
main{{max-width:980px;margin:0 auto;padding:24px 16px}} h1{{margin:.2em 0}} .muted{{color:var(--muted)}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:14px 0}}
table{{border-collapse:collapse;width:100%}} th,td{{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left}} .num{{text-align:right}}
.wrap{{overflow-x:auto}} .sev{{font-size:12px;padding:1px 8px;border-radius:99px;border:1px solid currentColor}}
.high{{color:var(--high)}} .medium{{color:var(--med)}} .low{{color:var(--low)}} code{{font-size:13px}}
</style></head><body><main>
<h1>Supply-chain anomaly report</h1><p class="muted">{m['date_start']} to {m['date_end']} · {t['anomalies']} anomalies ({t['high']} high, {t['medium']} medium, {t['low']} low)</p>
<section class="card"><h2>Executive summary</h2><p>{e(run['executive_summary'])}</p></section>
<h2>Incidents</h2><ul>{inc or '<li>No linked incidents.</li>'}</ul>
<h2>Findings</h2><div class="wrap"><table><tr><th>ID</th><th>Type</th><th>Severity</th><th>Entity</th><th>Window</th><th class="num">Value at risk</th></tr>{''.join(rows)}</table></div>
{''.join(cards)}
<h2>Data quality notes</h2><ul>{dq}</ul>
<p class="muted">Confidence values are ordinal heuristics. Value at risk is an estimate and overlapping findings can double count. The agent proposes actions; nothing runs without human approval.</p>
</main></body></html>"""
