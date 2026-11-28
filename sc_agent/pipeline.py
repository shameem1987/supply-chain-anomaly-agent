from __future__ import annotations

from collections import Counter

from .actions import ActionStore
from .config import Config
from .data import Dataset
from .detectors import detect_all
from .investigator import investigate_all


def build_run(ds: Dataset, cfg: Config, narrator) -> tuple[dict, ActionStore]:
    anomalies = detect_all(ds, cfg)
    findings = investigate_all(ds, anomalies, cfg)
    sev = Counter(a.severity for a in anomalies)
    store = ActionStore("unused")
    store.actions = [act for f in findings for act in f.actions]

    by_id = {f.anomaly.id: f for f in findings}
    incidents = []
    for f in findings:
        kids = [k for k in findings if k.parent == f.anomaly.id]
        if kids:
            incidents.append({"root_id": f.anomaly.id, "root_type": f.anomaly.type, "root_summary": f.anomaly.summary,
                              "child_ids": [k.anomaly.id for k in kids],
                              "combined_value_at_risk": round(f.anomaly.impact_value + sum(k.anomaly.impact_value for k in kids), 2)})
    incidents.sort(key=lambda i: -i["combined_value_at_risk"])

    needs = sum(1 for a in store.actions if a.risk != "low")
    run = {
        "meta": {"date_start": ds.start.isoformat(), "date_end": ds.end.isoformat(), "rows": {
            "demand": len(ds.demand), "inventory": len(ds.inventory), "shipments": len(ds.shipments)},
            "config": cfg.to_dict()},
        "data_quality": ds.issues,
        "totals": {"anomalies": len(anomalies), "high": sev["high"], "medium": sev["medium"], "low": sev["low"],
                   "investigated": len(findings), "by_type": dict(Counter(a.type for a in anomalies))},
        "incidents": incidents,
        "actions_summary": {"total": len(store.actions), "needs_approval": needs},
        "findings": [],
    }
    for f in findings:
        d = f.to_dict()
        d["narrative"] = narrator.finding(f)
        run["findings"].append(d)
    run["executive_summary"] = narrator.executive(run)
    run["uninvestigated"] = [a.to_dict() for a in anomalies[len(findings):]]
    return run, store
