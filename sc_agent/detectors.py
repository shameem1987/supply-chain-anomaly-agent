"""Statistical detectors. Deterministic, explainable, no ML training required.

Method summary
  demand               modified z-score vs the SAME-WEEKDAY baseline of the previous 8 weeks (robust to seasonality)
  stockout_risk        days of cover vs inbound supply that is actually on time
  inventory_residual   on_hand(t) - [on_hand(t-1) - demand(t) + receipts(t)]  (books-vs-physical reconciliation)
  supplier_degradation recent lateness vs baseline lateness (z-test with a variance floor)
  price_spike          unit cost vs median of previous orders for the SKU
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from statistics import mean, median, pstdev

from .config import Config
from .data import Dataset


@dataclass
class Anomaly:
    type: str
    entity: dict
    start: date
    end: date
    observed: float
    expected: float
    score: float
    impact_value: float
    id: str = ""
    severity: str = "low"
    summary: str = ""
    evidence: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["start"], d["end"] = self.start.isoformat(), self.end.isoformat()
        return d


# ---------------------------------------------------------------- helpers
def mod_z(x: float, baseline: list[float], floor: float) -> float:
    """Modified z-score (Iglewicz-Hoaglin) using MAD, with a scale floor to avoid division blow-ups."""
    m = median(baseline)
    mad = median(abs(v - m) for v in baseline)
    scale = max(mad / 0.6745, floor)
    return (x - m) / scale


def merge_events(points: list[tuple[date, dict]], max_gap_days: int = 1) -> list[list[tuple[date, dict]]]:
    """Group consecutive flagged days into one event."""
    groups: list[list] = []
    for p in sorted(points, key=lambda x: x[0]):
        if groups and (p[0] - groups[-1][-1][0]).days <= max_gap_days:
            groups[-1].append(p)
        else:
            groups.append([p])
    return groups


# ---------------------------------------------------------------- demand
def detect_demand(ds: Dataset, cfg: Config) -> list[Anomaly]:
    out: list[Anomaly] = []
    for (sku, region), series in ds.demand_series.items():
        by_date = dict(series)
        flagged: dict[str, list] = {"spike": [], "drop": []}
        for dt, x in series:
            prior = [by_date[dt - timedelta(days=7 * k)] for k in range(1, 9) if (dt - timedelta(days=7 * k)) in by_date]
            if len(prior) < cfg.demand_min_baseline_points:
                continue
            m = median(prior)
            if m <= 0:
                continue
            z = mod_z(x, prior, floor=0.08 * m)
            rel = (x - m) / m
            if abs(z) >= cfg.demand_z and abs(rel) >= cfg.demand_min_rel_change:
                flagged["spike" if z > 0 else "drop"].append((dt, {"x": x, "m": m, "z": z}))
        cost = ds.sku_unit_cost.get(sku, 0.0)
        for kind, pts in flagged.items():
            for g in merge_events(pts):
                obs, exp = sum(p["x"] for _, p in g), sum(p["m"] for _, p in g)
                out.append(Anomaly(
                    type=f"demand_{kind}", entity={"sku": sku, "region": region},
                    start=g[0][0], end=g[-1][0], observed=obs, expected=exp,
                    score=round(max(abs(p["z"]) for _, p in g), 1),
                    impact_value=round(abs(obs - exp) * cost, 2),
                    evidence={"days": len(g), "units_observed": round(obs), "units_expected": round(exp),
                              "pct_vs_expected": round((obs / exp - 1) * 100, 1), "unit_cost": round(cost, 2)}))
    return out


# ---------------------------------------------------------------- inventory
def receipts_by_day(ds: Dataset) -> dict[tuple, float]:
    r: dict[tuple, float] = {}
    for s in ds.shipments:
        if s["received_date"]:
            k = (s["sku"], s["warehouse"], s["received_date"])
            r[k] = r.get(k, 0.0) + s["qty_received"]
    return r


def avg_daily_demand(ds: Dataset, sku: str, region: str, end: date, window: int) -> float:
    vals = [u for d, u in ds.demand_series.get((sku, region), []) if end - timedelta(days=window) < d <= end]
    return mean(vals) if vals else 0.0


def detect_inventory_residual(ds: Dataset, cfg: Config) -> list[Anomaly]:
    out: list[Anomaly] = []
    rec = receipts_by_day(ds)
    for (sku, wh), series in ds.inv_series.items():
        region = ds.region_for(wh)
        dem = dict(ds.demand_series.get((sku, region), []))
        cost = ds.sku_unit_cost.get(sku, 0.0)
        for (d0, prev), (d1, cur) in zip(series, series[1:]):
            if (d1 - d0).days != 1 or d1 not in dem:
                continue
            expected = prev - dem[d1] + rec.get((sku, wh, d1), 0.0)
            if cur <= 0 or expected <= 0:        # stockout days are censored: we cannot reconcile them
                continue
            resid = cur - expected
            avg = avg_daily_demand(ds, sku, region, d1, 28)
            if abs(resid) >= max(cfg.residual_min_abs_days_of_demand * avg, cfg.residual_min_rel_on_hand * prev):
                out.append(Anomaly(
                    type="inventory_residual", entity={"sku": sku, "warehouse": wh}, start=d1, end=d1,
                    observed=cur, expected=expected, score=round(abs(resid) / max(avg, 1), 1),
                    impact_value=round(abs(resid) * cost, 2),
                    evidence={"residual_units": round(resid), "expected_on_hand": round(expected), "actual_on_hand": round(cur),
                              "direction": "loss/shrinkage" if resid < 0 else "unrecorded gain", "unit_cost": round(cost, 2)}))
    return out


# ---------------------------------------------------------------- stock cover / stockout risk
def open_inbound(ds: Dataset, sku: str, wh: str, on: date) -> list[dict]:
    return [s for s in ds.ships_by_sku_wh.get((sku, wh), [])
            if s["order_date"] <= on and (s["received_date"] is None or s["received_date"] > on)]


def detect_stockout_risk(ds: Dataset, cfg: Config) -> list[Anomaly]:
    out: list[Anomaly] = []
    for (sku, wh), series in ds.inv_series.items():
        region = ds.region_for(wh)
        cost = ds.sku_unit_cost.get(sku, 0.0)
        flagged = []
        for dt, on_hand in series:
            avg = avg_daily_demand(ds, sku, region, dt, cfg.cover_window_days)
            if avg <= 0:
                continue
            cover = on_hand / avg
            if cover >= cfg.min_cover_days:
                continue
            # supply counts only if it is NOT overdue and is promised within the cover window
            helps = [s for s in open_inbound(ds, sku, wh, dt) if dt <= s["promised_date"] <= dt + timedelta(days=cover)]
            if not helps:
                flagged.append((dt, {"cover": cover, "avg": avg, "on_hand": on_hand}))
        for g in merge_events(flagged, max_gap_days=2):
            worst = min(p["cover"] for _, p in g)
            avg = g[0][1]["avg"]
            days_exposed = len(g)
            out.append(Anomaly(
                type="stockout_risk", entity={"sku": sku, "warehouse": wh}, start=g[0][0], end=g[-1][0],
                observed=round(worst, 1), expected=cfg.min_cover_days, score=round(cfg.min_cover_days - worst, 1),
                impact_value=round(avg * days_exposed * cost, 2),
                evidence={"min_cover_days": round(worst, 1), "avg_daily_demand": round(avg, 1), "days_at_risk": days_exposed,
                          "min_cover_threshold": cfg.min_cover_days}))
    return out


# ---------------------------------------------------------------- supplier
def detect_supplier(ds: Dataset, cfg: Config) -> list[Anomaly]:
    out: list[Anomaly] = []
    for sup, ships in ds.ships_by_supplier.items():
        done = sorted((s for s in ships if s["received_date"]), key=lambda s: s["received_date"])
        if len(done) < cfg.supplier_min_recent + cfg.supplier_min_baseline:
            continue
        late = lambda s: (s["received_date"] - s["promised_date"]).days
        flagged = []
        d = done[0]["received_date"] + timedelta(days=cfg.supplier_recent_days)
        while d <= ds.end:
            recent = [late(s) for s in done if d - timedelta(days=cfg.supplier_recent_days) < s["received_date"] <= d]
            base = [late(s) for s in done if d - timedelta(days=cfg.supplier_baseline_days) < s["received_date"] <= d - timedelta(days=cfg.supplier_recent_days)]
            if len(recent) >= cfg.supplier_min_recent and len(base) >= cfg.supplier_min_baseline:
                sd = max(pstdev(base), 0.75)
                z = (mean(recent) - mean(base)) / (sd / math.sqrt(len(recent)))
                inc = mean(recent) - mean(base)
                if z >= cfg.supplier_z and inc >= cfg.supplier_min_delay_increase_days:
                    flagged.append((d, {"recent": mean(recent), "base": mean(base), "z": z, "n": len(recent)}))
            d += timedelta(days=1)
        for g in merge_events(flagged, max_gap_days=3):
            peak = max(g, key=lambda p: p[1]["z"])[1]
            exposure = sum(s["qty_ordered"] * s["unit_cost"] for s in ships
                           if s["order_date"] >= g[0][0] - timedelta(days=cfg.supplier_recent_days) and (s["received_date"] is None or late(s) > 0))
            out.append(Anomaly(
                type="supplier_degradation", entity={"supplier": sup}, start=g[0][0], end=g[-1][0],
                observed=round(peak["recent"], 1), expected=round(peak["base"], 1), score=round(peak["z"], 1),
                impact_value=round(exposure * 0.05, 2),          # 5% of late order value as a conservative carrying/expedite proxy
                evidence={"recent_mean_days_late": round(peak["recent"], 1), "baseline_mean_days_late": round(peak["base"], 1),
                          "shipments_in_recent_window": peak["n"], "z": round(peak["z"], 1), "late_order_value": round(exposure)}))
    return out


# ---------------------------------------------------------------- price
def detect_price(ds: Dataset, cfg: Config) -> list[Anomaly]:
    out: list[Anomaly] = []
    by_sku: dict[str, list[dict]] = {}
    for s in sorted(ds.shipments, key=lambda x: x["order_date"]):
        by_sku.setdefault(s["sku"], []).append(s)
    for sku, ships in by_sku.items():
        flagged = []
        for i, s in enumerate(ships):
            hist = [x["unit_cost"] for x in ships[max(0, i - 10):i]]
            if len(hist) < cfg.price_min_history:
                continue
            m = median(hist)
            z, rel = mod_z(s["unit_cost"], hist, floor=0.01 * m), (s["unit_cost"] - m) / m
            if z >= cfg.price_z and rel >= cfg.price_min_rel_change:
                flagged.append((s["order_date"], {"cost": s["unit_cost"], "m": m, "z": z, "qty": s["qty_ordered"]}))
        for g in merge_events(flagged, max_gap_days=45):
            avg_new, base = mean(p["cost"] for _, p in g), mean(p["m"] for _, p in g)
            out.append(Anomaly(
                type="price_spike", entity={"sku": sku}, start=g[0][0], end=g[-1][0],
                observed=round(avg_new, 2), expected=round(base, 2), score=round(max(p["z"] for _, p in g), 1),
                impact_value=round(sum((p["cost"] - p["m"]) * p["qty"] for _, p in g), 2),
                evidence={"orders_affected": len(g), "new_unit_cost": round(avg_new, 2), "baseline_unit_cost": round(base, 2),
                          "pct_increase": round((avg_new / base - 1) * 100, 1)}))
    return out


# ---------------------------------------------------------------- orchestration
SUMMARIES = {
    "demand_spike": "Demand for {sku} in {region} ran {pct}% above the weekday baseline ({start} to {end}).",
    "demand_drop": "Demand for {sku} in {region} ran {pct}% below the weekday baseline ({start} to {end}).",
    "stockout_risk": "{sku} at {warehouse} fell to {cover} days of cover with no on-time inbound supply ({start} to {end}).",
    "inventory_residual": "{sku} at {warehouse}: on-hand differs from book by {resid} units on {start} ({direction}).",
    "supplier_degradation": "{supplier} deliveries are running {recent} days late vs {base} baseline (since {start}).",
    "price_spike": "{sku} unit cost rose {pct}% ({base} to {new}) on orders from {start}.",
}


def _summary(a: Anomaly) -> str:
    e, ev = a.entity, a.evidence
    return SUMMARIES[a.type].format(
        sku=e.get("sku"), region=e.get("region"), warehouse=e.get("warehouse"), supplier=e.get("supplier"),
        start=a.start.isoformat(), end=a.end.isoformat(), pct=abs(ev.get("pct_vs_expected", ev.get("pct_increase", 0))),
        cover=ev.get("min_cover_days"), resid=abs(ev.get("residual_units", 0)), direction=ev.get("direction"),
        recent=ev.get("recent_mean_days_late"), base=ev.get("baseline_mean_days_late", ev.get("baseline_unit_cost")),
        new=ev.get("new_unit_cost"))


def detect_all(ds: Dataset, cfg: Config | None = None) -> list[Anomaly]:
    cfg = cfg or Config()
    found = [*detect_demand(ds, cfg), *detect_inventory_residual(ds, cfg), *detect_stockout_risk(ds, cfg),
             *detect_supplier(ds, cfg), *detect_price(ds, cfg)]
    for a in found:
        a.severity = "high" if a.impact_value >= cfg.high_impact else "medium" if a.impact_value >= cfg.medium_impact else "low"
        a.summary = _summary(a)
    found.sort(key=lambda a: (-a.impact_value, a.start))
    for i, a in enumerate(found, 1):
        a.id = f"A{i:03d}"
    return found
