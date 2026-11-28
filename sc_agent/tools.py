"""Read-only investigation tools. The agent can ONLY call tools in this allow-list, and none can modify data."""
from __future__ import annotations

from datetime import date, timedelta
from statistics import mean

from .config import Config
from .data import Dataset
from .detectors import avg_daily_demand, open_inbound, receipts_by_day


def _at(series: list[tuple], on: date):
    """Last value at or before `on`."""
    val = None
    for d, v in series:
        if d <= on:
            val = v
        else:
            break
    return val


class Toolbox:
    NAMES = ("stock_cover", "inbound", "supplier_performance", "price_history", "cross_region_demand",
             "other_warehouse_cover", "open_exposure", "inventory_context")

    def __init__(self, ds: Dataset, cfg: Config) -> None:
        self.ds, self.cfg = ds, cfg

    def call(self, name: str, **kw) -> dict:
        if name not in self.NAMES:
            raise ValueError(f"tool '{name}' is not in the allow-list")
        return getattr(self, name)(**kw)

    # ------------------------------------------------------------------
    def stock_cover(self, sku: str, warehouse: str, on: date) -> dict:
        region = self.ds.region_for(warehouse)
        on_hand = _at(self.ds.inv_series.get((sku, warehouse), []), on)
        avg = avg_daily_demand(self.ds, sku, region, on, self.cfg.cover_window_days)
        cover = (on_hand / avg) if (on_hand is not None and avg > 0) else None
        facts = ([f"{sku} at {warehouse} on {on}: on-hand {round(on_hand)} units, avg demand {round(avg, 1)}/day, cover {round(cover, 1)} days"]
                 if cover is not None else [f"{sku} at {warehouse}: no inventory or demand data on {on}"])
        return {"facts": facts, "data": {"on_hand": on_hand, "avg_daily_demand": avg, "cover_days": cover}}

    def inbound(self, sku: str, warehouse: str, on: date) -> dict:
        rows = []
        for s in open_inbound(self.ds, sku, warehouse, on):
            overdue = (on - s["promised_date"]).days
            rows.append({"ship_id": s["ship_id"], "supplier": s["supplier"], "qty": s["qty_ordered"],
                         "promised": s["promised_date"].isoformat(), "days_overdue": max(overdue, 0)})
        if not rows:
            facts = [f"No open inbound shipments for {sku} at {warehouse} on {on}"]
        else:
            facts = [f"{r['ship_id']}: {round(r['qty'])} units promised {r['promised']}"
                     + (f", {r['days_overdue']} days overdue" if r["days_overdue"] else ", on schedule") for r in rows]
        return {"facts": facts, "data": {"open": rows, "overdue": [r for r in rows if r["days_overdue"] > 0]}}

    def supplier_performance(self, supplier: str, on: date) -> dict:
        done = [s for s in self.ds.ships_by_supplier.get(supplier, []) if s["received_date"] and s["received_date"] <= on]
        late = lambda s: (s["received_date"] - s["promised_date"]).days
        rc, bs = self.cfg.supplier_recent_days, self.cfg.supplier_baseline_days
        recent = [s for s in done if on - timedelta(days=rc) < s["received_date"] <= on]
        base = [s for s in done if on - timedelta(days=bs) < s["received_date"] <= on - timedelta(days=rc)]
        r_late = mean(late(s) for s in recent) if recent else None
        b_late = mean(late(s) for s in base) if base else None
        facts = [f"{supplier}: last {rc} days mean lateness {round(r_late, 1)} days over {len(recent)} receipts; baseline {round(b_late, 1)} days over {len(base)} receipts"
                 if (r_late is not None and b_late is not None) else f"{supplier}: not enough receipts to compare performance on {on}"]
        return {"facts": facts, "data": {"recent_late": r_late, "baseline_late": b_late, "n_recent": len(recent), "n_base": len(base)}}

    def price_history(self, sku: str) -> dict:
        ships = sorted((s for s in self.ds.shipments if s["sku"] == sku), key=lambda s: s["order_date"])[-8:]
        rows = [{"date": s["order_date"].isoformat(), "unit_cost": s["unit_cost"]} for s in ships]
        facts = ["Recent unit costs for {}: {}".format(sku, ", ".join(f"{r['unit_cost']} ({r['date']})" for r in rows))] if rows else []
        return {"facts": facts, "data": {"orders": rows}}

    def cross_region_demand(self, sku: str, start: date, end: date) -> dict:
        out, facts = {}, []
        for (s, region), series in self.ds.demand_series.items():
            if s != sku:
                continue
            win = [u for d, u in series if start <= d <= end]
            prev = [u for d, u in series if start - timedelta(days=28) <= d < start]
            if win and prev:
                pct = (mean(win) / mean(prev) - 1) * 100
                out[region] = pct
                facts.append(f"{sku} {region}: avg demand {round(mean(win), 1)}/day in window vs {round(mean(prev), 1)}/day prior 4 weeks ({round(pct, 1):+})%")
        return {"facts": facts, "data": {"pct_by_region": out}}

    def other_warehouse_cover(self, sku: str, on: date, exclude: str) -> dict:
        rows, facts = [], []
        for (s, wh), series in self.ds.inv_series.items():
            if s != sku or wh == exclude:
                continue
            c = self.stock_cover(sku, wh, on)["data"]
            if c["cover_days"] is not None:
                rows.append({"warehouse": wh, "on_hand": c["on_hand"], "cover_days": c["cover_days"], "avg_daily_demand": c["avg_daily_demand"]})
                facts.append(f"{sku} at {wh}: {round(c['cover_days'], 1)} days of cover ({round(c['on_hand'])} units)")
        return {"facts": facts, "data": {"warehouses": rows}}

    def open_exposure(self, supplier: str, on: date) -> dict:
        ships = [s for s in self.ds.ships_by_supplier.get(supplier, [])
                 if s["order_date"] <= on and (s["received_date"] is None or s["received_date"] > on)]
        value = sum(s["qty_ordered"] * s["unit_cost"] for s in ships)
        overdue = [s for s in ships if s["promised_date"] < on]
        facts = [f"{supplier} has {len(ships)} open PO(s) worth {round(value)}; {len(overdue)} already past their promised date"]
        return {"facts": facts, "data": {"open_pos": len(ships), "open_value": value, "overdue_pos": len(overdue)}}

    def inventory_context(self, sku: str, warehouse: str, on: date) -> dict:
        series = dict(self.ds.inv_series.get((sku, warehouse), []))
        region = self.ds.region_for(warehouse)
        dem = dict(self.ds.demand_series.get((sku, region), []))
        prev, cur = series.get(on - timedelta(days=1)), series.get(on)
        rec = receipts_by_day(self.ds).get((sku, warehouse, on), 0.0)
        if prev is None or cur is None:
            return {"facts": [], "data": {}}
        expected = prev - dem.get(on, 0) + rec
        facts = [f"{sku} at {warehouse} on {on}: opening {round(prev)}, demand {round(dem.get(on, 0))}, receipts {round(rec)}, expected closing {round(expected)}, actual {round(cur)}"]
        return {"facts": facts, "data": {"opening": prev, "demand": dem.get(on, 0), "receipts": rec, "expected": expected, "actual": cur}}
