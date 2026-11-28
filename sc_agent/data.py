"""Load and validate the three input CSVs. Bad rows are skipped and REPORTED, never silently dropped."""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

REQUIRED = {
    "demand.csv": ["date", "sku", "region", "units"],
    "inventory.csv": ["date", "sku", "warehouse", "on_hand"],
    "shipments.csv": ["ship_id", "supplier", "sku", "warehouse", "order_date", "promised_date",
                      "received_date", "qty_ordered", "qty_received", "unit_cost"],
}


class DataError(Exception):
    pass


def _date(s: str) -> date:
    return date.fromisoformat(s.strip())


def _num(s: str) -> float:
    return float(s.strip())


@dataclass
class Dataset:
    demand: list[dict] = field(default_factory=list)
    inventory: list[dict] = field(default_factory=list)
    shipments: list[dict] = field(default_factory=list)
    region_to_wh: dict = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._built = False

    # ---- indexes (built once) -------------------------------------------------
    def build(self) -> "Dataset":
        self.demand_series: dict[tuple, list[tuple]] = defaultdict(list)
        for r in self.demand:
            self.demand_series[(r["sku"], r["region"])].append((r["date"], r["units"]))
        self.inv_series: dict[tuple, list[tuple]] = defaultdict(list)
        for r in self.inventory:
            self.inv_series[(r["sku"], r["warehouse"])].append((r["date"], r["on_hand"]))
        for s in (*self.demand_series.values(), *self.inv_series.values()):
            s.sort()
        self.ships_by_sku_wh: dict[tuple, list[dict]] = defaultdict(list)
        self.ships_by_supplier: dict[str, list[dict]] = defaultdict(list)
        for s in sorted(self.shipments, key=lambda x: x["order_date"]):
            self.ships_by_sku_wh[(s["sku"], s["warehouse"])].append(s)
            self.ships_by_supplier[s["supplier"]].append(s)
        sup = defaultdict(Counter)
        cost = defaultdict(list)
        for s in self.shipments:
            sup[s["sku"]][s["supplier"]] += 1
            cost[s["sku"]].append(s["unit_cost"])
        self.sku_supplier = {k: c.most_common(1)[0][0] for k, c in sup.items()}
        self.sku_unit_cost = {k: sum(v) / len(v) for k, v in cost.items()}
        self.wh_to_region = {v: k for k, v in self.region_to_wh.items()}
        dates = [d for s in self.demand_series.values() for d, _ in s]
        self.start, self.end = (min(dates), max(dates)) if dates else (None, None)
        self._built = True
        return self

    def warehouse_for(self, region: str) -> str:
        return self.region_to_wh.get(region, f"WH-{region}")

    def region_for(self, warehouse: str) -> str:
        return self.wh_to_region.get(warehouse, warehouse.replace("WH-", ""))


def _read(path: Path, required: list[str], issues: list[str], parse) -> list[dict]:
    if not path.exists():
        raise DataError(f"missing file: {path}")
    out: list[dict] = []
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in required if c not in (reader.fieldnames or [])]
        if missing:
            raise DataError(f"{path.name}: missing columns {missing}. Found: {reader.fieldnames}")
        for i, row in enumerate(reader, start=2):          # line 1 is the header
            try:
                out.append(parse(row))
            except (ValueError, KeyError, AttributeError) as e:
                issues.append(f"{path.name} line {i}: skipped ({e})")
    return out


def load_dir(directory: str | Path, region_to_wh: dict | None = None) -> Dataset:
    d, issues = Path(directory), []

    def p_demand(r):
        u = _num(r["units"])
        if u < 0:
            raise ValueError("negative units")
        return {"date": _date(r["date"]), "sku": r["sku"].strip(), "region": r["region"].strip(), "units": u}

    def p_inv(r):
        u = _num(r["on_hand"])
        if u < 0:
            raise ValueError("negative on_hand")
        return {"date": _date(r["date"]), "sku": r["sku"].strip(), "warehouse": r["warehouse"].strip(), "on_hand": u}

    def p_ship(r):
        rec = (r["received_date"] or "").strip()
        s = {"ship_id": r["ship_id"].strip(), "supplier": r["supplier"].strip(), "sku": r["sku"].strip(),
             "warehouse": r["warehouse"].strip(), "order_date": _date(r["order_date"]),
             "promised_date": _date(r["promised_date"]), "received_date": _date(rec) if rec else None,
             "qty_ordered": _num(r["qty_ordered"]),
             "qty_received": _num(r["qty_received"]) if (r["qty_received"] or "").strip() else 0.0,
             "unit_cost": _num(r["unit_cost"])}
        if s["promised_date"] < s["order_date"]:
            raise ValueError("promised_date before order_date")
        if s["received_date"] and s["received_date"] < s["order_date"]:
            raise ValueError("received_date before order_date")
        if s["unit_cost"] <= 0 or s["qty_ordered"] <= 0:
            raise ValueError("non-positive cost or quantity")
        return s

    ds = Dataset(
        demand=_read(d / "demand.csv", REQUIRED["demand.csv"], issues, p_demand),
        inventory=_read(d / "inventory.csv", REQUIRED["inventory.csv"], issues, p_inv),
        shipments=_read(d / "shipments.csv", REQUIRED["shipments.csv"], issues, p_ship),
        region_to_wh=region_to_wh or {}, issues=issues,
    )
    _dedupe(ds)
    if not ds.demand:
        raise DataError("demand.csv has no valid rows")
    if not ds.region_to_wh:
        ds.region_to_wh = {r: f"WH-{r}" for r in sorted({x["region"] for x in ds.demand})}
    ds.build()
    _quality_checks(ds)
    return ds


def _dedupe(ds: Dataset) -> None:
    for name, rows, key in (("demand", ds.demand, lambda r: (r["date"], r["sku"], r["region"])),
                            ("inventory", ds.inventory, lambda r: (r["date"], r["sku"], r["warehouse"])),
                            ("shipments", ds.shipments, lambda r: r["ship_id"])):
        seen, kept, dup = set(), [], 0
        for r in rows:
            k = key(r)
            if k in seen:
                dup += 1
                continue
            seen.add(k)
            kept.append(r)
        if dup:
            ds.issues.append(f"{name}: {dup} duplicate row(s) removed (first occurrence kept)")
        rows[:] = kept


def _quality_checks(ds: Dataset) -> None:
    gaps = 0
    for series in ds.demand_series.values():
        days = {d for d, _ in series}
        n = (series[-1][0] - series[0][0]).days + 1
        gaps += n - len(days)
    if gaps:
        ds.issues.append(f"demand: {gaps} missing day(s) across series; baselines use available days only")
    if ds.end and ds.start and (ds.end - ds.start).days < 56:
        ds.issues.append("less than 8 weeks of history: weekday baselines will be weak")
    skus_no_ship = {s for s, _ in ds.demand_series} - {s["sku"] for s in ds.shipments}
    if skus_no_ship:
        ds.issues.append(f"{len(skus_no_ship)} SKU(s) have demand but no shipments: value-at-risk uses cost 0")
