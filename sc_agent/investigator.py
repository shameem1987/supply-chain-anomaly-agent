"""The agent loop: for each anomaly -> PLAN tool calls -> ACT (bounded) -> OBSERVE -> CONCLUDE.

The default planner is rule-based (deterministic, auditable, free). Every step is recorded in a trace so a
reviewer can see exactly what the agent looked at before it reached a conclusion.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import timedelta

from .actions import ActionProposal
from .config import Config
from .data import Dataset
from .detectors import Anomaly
from .tools import Toolbox


@dataclass
class Finding:
    anomaly: Anomaly
    trace: list = field(default_factory=list)          # [{step, tool, args, facts}]
    facts: list = field(default_factory=list)
    hypotheses: list = field(default_factory=list)     # [{statement, confidence, basis}]
    actions: list = field(default_factory=list)        # [ActionProposal]
    parent: str | None = None                          # anomaly id of the suspected root cause

    def to_dict(self) -> dict:
        return {"anomaly": self.anomaly.to_dict(), "trace": self.trace, "facts": self.facts,
                "hypotheses": self.hypotheses, "actions": [a.to_dict() for a in self.actions], "parent": self.parent}


def _conf(base: float, corroborating: int) -> float:
    """Ordinal confidence: 0.60 + 0.10 per independent corroborating signal, capped at 0.95. NOT a probability."""
    return round(min(0.95, base + 0.10 * corroborating), 2)


class Investigator:
    def __init__(self, ds: Dataset, cfg: Config) -> None:
        self.ds, self.cfg, self.tools = ds, cfg, Toolbox(ds, cfg)
        self._n_actions = 0

    # ---------------------------------------------------------------- planning
    def plan(self, a: Anomaly) -> list[tuple[str, dict]]:
        e, ds = a.entity, self.ds
        sup = ds.sku_supplier.get(e.get("sku", ""), "")
        if a.type in ("demand_spike", "demand_drop"):
            wh = ds.warehouse_for(e["region"])
            return [("cross_region_demand", dict(sku=e["sku"], start=a.start, end=a.end)),
                    ("stock_cover", dict(sku=e["sku"], warehouse=wh, on=a.end)),
                    ("inbound", dict(sku=e["sku"], warehouse=wh, on=a.end)),
                    ("other_warehouse_cover", dict(sku=e["sku"], on=a.end, exclude=wh)),
                    ("supplier_performance", dict(supplier=sup, on=a.end))]
        if a.type == "stockout_risk":
            return [("stock_cover", dict(sku=e["sku"], warehouse=e["warehouse"], on=a.start)),
                    ("inbound", dict(sku=e["sku"], warehouse=e["warehouse"], on=a.start)),
                    ("supplier_performance", dict(supplier=sup, on=a.start)),
                    ("other_warehouse_cover", dict(sku=e["sku"], on=a.start, exclude=e["warehouse"]))]
        if a.type == "inventory_residual":
            return [("inventory_context", dict(sku=e["sku"], warehouse=e["warehouse"], on=a.start))]
        if a.type == "supplier_degradation":
            return [("supplier_performance", dict(supplier=e["supplier"], on=a.end)),
                    ("open_exposure", dict(supplier=e["supplier"], on=a.end))]
        if a.type == "price_spike":
            return [("price_history", dict(sku=e["sku"]))]
        return []

    # ---------------------------------------------------------------- loop
    def investigate(self, a: Anomaly) -> Finding:
        f = Finding(a)
        obs: dict[str, dict] = {}
        for step, (tool, kw) in enumerate(self.plan(a)[: self.cfg.max_steps_per_anomaly], start=1):
            try:
                r = self.tools.call(tool, **kw)
            except Exception as e:  # a failing tool must not abort the investigation
                r = {"facts": [f"tool {tool} failed: {type(e).__name__}"], "data": {}}
            obs[tool] = r["data"]
            f.trace.append({"step": step, "tool": tool, "args": {k: str(v) for k, v in kw.items()}, "facts": r["facts"]})
            f.facts.extend(r["facts"])
        f.facts.insert(0, a.summary)
        self._conclude(f, obs)
        return f

    # ---------------------------------------------------------------- reasoning
    def _act(self, f: Finding, type_: str, params: dict, rationale: str, risk: str) -> None:
        self._n_actions += 1
        f.actions.append(ActionProposal(f"ACT-{self._n_actions:03d}", f.anomaly.id, type_, params, rationale, risk))

    def _conclude(self, f: Finding, obs: dict) -> None:
        a, e, cfg = f.anomaly, f.anomaly.entity, self.cfg
        if a.type == "demand_spike":
            xr = obs.get("cross_region_demand", {}).get("pct_by_region", {})
            others = [v for r, v in xr.items() if r != e["region"]]
            local = bool(others) and max(others) < cfg.demand_min_rel_change * 100 / 2
            cover = obs.get("stock_cover", {}).get("cover_days")
            overdue = obs.get("inbound", {}).get("overdue", [])
            f.hypotheses.append({"statement": f"Demand surge is {'localized to ' + e['region'] if local else 'visible across several regions'}.",
                                 "confidence": _conf(0.6, 1 if xr else 0), "basis": "cross-region comparison"})
            donors = [w for w in obs.get("other_warehouse_cover", {}).get("warehouses", []) if w["cover_days"] and w["cover_days"] >= 3 * cfg.min_cover_days]
            if local and donors:
                d = max(donors, key=lambda w: w["cover_days"])
                qty = int(min(a.evidence["units_observed"] - a.evidence["units_expected"], d["on_hand"] * 0.25))
                self._act(f, "reallocate_stock", {"sku": e["sku"], "from": d["warehouse"], "to": self.ds.warehouse_for(e["region"]), "qty": qty},
                          f"Local surge; {d['warehouse']} holds {round(d['cover_days'], 1)} days of cover.", "medium")
            if cover is not None and cover < cfg.min_cover_days:
                f.hypotheses.append({"statement": f"The surge has depleted stock to {round(cover, 1)} days of cover.", "confidence": _conf(0.6, 2), "basis": "stock cover tool"})
                self._act(f, "expedite_po", {"sku": e["sku"], "warehouse": self.ds.warehouse_for(e["region"]), "reason": "demand surge"},
                          "Cover is below the minimum threshold.", "medium")
            if not f.actions:
                self._act(f, "notify_planner", {"sku": e["sku"], "region": e["region"], "note": "demand surge, stock adequate"},
                          "Surge detected but cover and inbound supply look adequate; monitor.", "low")
        elif a.type == "demand_drop":
            f.hypotheses.append({"statement": "Demand fell sharply versus the weekday baseline; possible stock-out upstream, promotion end, or data feed issue.",
                                 "confidence": 0.55, "basis": "pattern only; no causal evidence in this dataset"})
            self._act(f, "adjust_forecast", {"sku": e["sku"], "region": e["region"], "note": "validate the drop before reducing replenishment"},
                      "Confirm whether the drop is real before acting on it.", "low")
        elif a.type == "inventory_residual":
            r = a.evidence["residual_units"]
            f.hypotheses.append({"statement": f"{abs(r)} units are unaccounted for ({a.evidence['direction']}); demand and receipts do not explain the change.",
                                 "confidence": 0.85, "basis": "books-vs-physical reconciliation"})
            self._act(f, "cycle_count", {"sku": e["sku"], "warehouse": e["warehouse"]},
                      "Reconcile physical stock and check for unrecorded transfers, damage or theft.", "low")
        elif a.type == "supplier_degradation":
            sp, ex = obs.get("supplier_performance", {}), obs.get("open_exposure", {})
            extra = math.ceil((a.observed - a.expected))
            f.hypotheses.append({"statement": f"{e['supplier']} lead times have lengthened by about {extra} days.", "confidence": _conf(0.6, 2 if sp.get("n_recent", 0) >= 8 else 1),
                                 "basis": "recent vs baseline lateness"})
            self._act(f, "escalate_supplier", {"supplier": e["supplier"], "days_late": round(a.observed, 1)}, "Raise with the supplier and request a recovery plan.", "low")
            self._act(f, "adjust_safety_stock", {"supplier": e["supplier"], "add_days_cover": extra}, "Offset longer lead times until performance recovers.", "low")
            if a.severity == "high":
                self._act(f, "qualify_alternate_supplier", {"supplier": e["supplier"]}, f"{ex.get('open_pos', 0)} open POs are exposed; reduce single-source risk.", "medium")
        elif a.type == "price_spike":
            f.hypotheses.append({"statement": f"Unit cost increased about {a.evidence['pct_increase']}%; check for a contract change, surcharge or invoice error.",
                                 "confidence": 0.7, "basis": "price history"})
            self._act(f, "review_contract_price", {"sku": e["sku"]}, "Compare PO price with the contract and recent invoices.", "low")
        elif a.type == "stockout_risk":
            sp, ib = obs.get("supplier_performance", {}), obs.get("inbound", {})
            late = sp.get("recent_late") is not None and sp.get("baseline_late") is not None and sp["recent_late"] - sp["baseline_late"] >= cfg.supplier_min_delay_increase_days
            n = (1 if ib.get("overdue") else 0) + (1 if late else 0)
            f.hypotheses.append({"statement": "No on-time inbound supply covers the remaining stock." + (" Supply is overdue." if ib.get("overdue") else ""),
                                 "confidence": _conf(0.6, n), "basis": "inbound + supplier tools"})
            self._act(f, "expedite_po", {"sku": e["sku"], "warehouse": e["warehouse"]}, "Cover is below threshold with no reliable supply.", "medium")
            donors = [w for w in obs.get("other_warehouse_cover", {}).get("warehouses", []) if w["cover_days"] and w["cover_days"] >= 3 * cfg.min_cover_days]
            if donors:
                d = max(donors, key=lambda w: w["cover_days"])
                self._act(f, "reallocate_stock", {"sku": e["sku"], "from": d["warehouse"], "to": e["warehouse"], "qty": int(d["on_hand"] * 0.2)},
                          f"{d['warehouse']} has {round(d['cover_days'], 1)} days of cover.", "medium")


def link_root_causes(findings: list[Finding], ds: Dataset, cfg: Config) -> None:
    """Attach stockout-risk findings to the most plausible root cause (supplier degradation or local demand spike)."""
    sup_f = [f for f in findings if f.anomaly.type == "supplier_degradation"]
    dem_f = [f for f in findings if f.anomaly.type == "demand_spike"]
    for f in findings:
        a = f.anomaly
        if a.type != "stockout_risk":
            continue
        sku, wh = a.entity["sku"], a.entity["warehouse"]
        for s in sup_f:
            if ds.sku_supplier.get(sku) == s.anomaly.entity["supplier"] and a.end >= s.anomaly.start - timedelta(days=21) and a.start <= s.anomaly.end:
                f.parent = s.anomaly.id
                f.hypotheses.insert(0, {"statement": f"Likely caused by {s.anomaly.entity['supplier']} delivery degradation ({s.anomaly.id}).", "confidence": 0.85,
                                        "basis": "same supplier, overlapping window"})
                break
        else:
            for d in dem_f:
                if d.anomaly.entity["sku"] == sku and ds.warehouse_for(d.anomaly.entity["region"]) == wh and abs((a.start - d.anomaly.start).days) <= 7:
                    f.parent = d.anomaly.id
                    f.hypotheses.insert(0, {"statement": f"Likely caused by the demand surge ({d.anomaly.id}).", "confidence": 0.8, "basis": "same SKU and region, overlapping window"})
                    break


def investigate_all(ds: Dataset, anomalies: list[Anomaly], cfg: Config) -> list[Finding]:
    inv = Investigator(ds, cfg)
    top = anomalies[: cfg.max_investigated]
    findings = [inv.investigate(a) for a in top]
    link_root_causes(findings, ds, cfg)
    return findings
