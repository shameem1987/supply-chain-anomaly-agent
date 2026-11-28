"""Deterministic synthetic data generator with INJECTED anomalies and ground truth.

Why: you cannot know a detector works unless you know what is hidden in the data.
The simulation is a standard (s,Q)-style replenishment world; anomalies are layered on top.
"""
from __future__ import annotations

import csv
import json
import random
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

REGIONS = ["NA", "EU", "APAC"]
WEEKDAY = [1.10, 1.05, 1.00, 1.00, 1.15, 0.80, 0.70]
SUPPLIERS = {"SUP-A": (7, ["SKU-001", "SKU-002", "SKU-003"]),
             "SUP-B": (10, ["SKU-004", "SKU-005", "SKU-006"]),
             "SUP-C": (14, ["SKU-007", "SKU-008"])}


def generate(seed: int = 7, days: int = 120, start: date = date(2026, 1, 1), hard: bool = False) -> tuple[dict, list[dict]]:
    """hard=True: noisier demand and subtler anomalies (smaller spikes, partial shrinkage, +12% price, +3 day delays)."""
    rng = random.Random(seed)
    noise = 0.10 if hard else 0.06
    skus = [s for _, (_, ss) in SUPPLIERS.items() for s in ss]
    supplier_of = {s: sup for sup, (_, ss) in SUPPLIERS.items() for s in ss}
    lead_of = {sup: lt for sup, (lt, _) in SUPPLIERS.items()}
    base = {(s, r): rng.randint(40, 120) for s in skus for r in REGIONS}
    cost = {s: round(rng.uniform(10, 50), 2) for s in skus}

    # anomaly plan (day offsets from start) and ground truth -----------------------------
    d = lambda n: start + timedelta(days=n)
    spike = ("SKU-002", "NA", 70, 73, 1.6 if hard else 2.6)
    drop = ("SKU-005", "EU", 85, 88, 0.55 if hard else 0.2)
    shrink = ("SKU-003", "WH-APAC", 95, 0.10 if hard else 0.40)
    sup_start, sup_extra = 80, (3 if hard else 6)                 # SUP-B actual lead time +6 days for orders placed from day 80
    price = ("SKU-006", 90, 1.12 if hard else 1.35)
    truth = [
        {"type": "demand_spike", "entity": {"sku": spike[0], "region": spike[1]}, "start": d(spike[2]).isoformat(), "end": d(spike[3]).isoformat()},
        {"type": "demand_drop", "entity": {"sku": drop[0], "region": drop[1]}, "start": d(drop[2]).isoformat(), "end": d(drop[3]).isoformat()},
        {"type": "inventory_residual", "entity": {"sku": shrink[0], "warehouse": shrink[1]}, "start": d(shrink[2]).isoformat(), "end": d(shrink[2]).isoformat()},
        {"type": "supplier_degradation", "entity": {"supplier": "SUP-B"}, "start": d(sup_start).isoformat(), "end": d(days - 1).isoformat()},
        {"type": "price_spike", "entity": {"sku": price[0]}, "start": d(price[1]).isoformat(), "end": d(days - 1).isoformat()},
    ]

    demand_rows, inv_rows, ships = [], [], []
    on_hand = {(s, f"WH-{r}"): base[(s, r)] * 20 for s in skus for r in REGIONS}
    open_ships: dict[tuple, list[dict]] = defaultdict(list)
    n_ship = 0

    for day in range(days):
        dt = d(day)
        for s in skus:
            for r in REGIONS:
                wh = f"WH-{r}"
                # 1. receipts
                for sh in [x for x in open_ships[(s, wh)] if x["_arrive"] == dt]:
                    on_hand[(s, wh)] += sh["qty_ordered"]
                    sh["received_date"], sh["qty_received"] = dt.isoformat(), sh["qty_ordered"]
                    open_ships[(s, wh)].remove(sh)
                # 2. demand (with weekday seasonality + noise + injected anomalies)
                dem = base[(s, r)] * WEEKDAY[dt.weekday()] * max(0.2, rng.gauss(1, noise))
                if (s, r) == spike[:2] and spike[2] <= day <= spike[3]:
                    dem *= spike[4]
                if (s, r) == drop[:2] and drop[2] <= day <= drop[3]:
                    dem *= drop[4]
                dem = int(round(dem))
                demand_rows.append((dt.isoformat(), s, r, dem))
                on_hand[(s, wh)] = max(0, on_hand[(s, wh)] - dem)
                # 3. injected shrinkage (unrecorded loss)
                if (s, wh) == shrink[:2] and day == shrink[2]:
                    on_hand[(s, wh)] = int(on_hand[(s, wh)] * (1 - shrink[3]))
                inv_rows.append((dt.isoformat(), s, wh, on_hand[(s, wh)]))
                # 4. replenishment: order when inventory position < reorder point
                lt = lead_of[supplier_of[s]]
                position = on_hand[(s, wh)] + sum(x["qty_ordered"] for x in open_ships[(s, wh)])
                if position < base[(s, r)] * lt * 1.5:
                    n_ship += 1
                    actual = lt + rng.choice([-1, 0, 0, 0, 1])
                    if supplier_of[s] == "SUP-B" and day >= sup_start:
                        actual += sup_extra
                    unit = cost[s] * rng.uniform(0.99, 1.01)
                    if s == price[0] and day >= price[1]:
                        unit *= price[2]
                    sh = {"ship_id": f"PO-{n_ship:05d}", "supplier": supplier_of[s], "sku": s, "warehouse": wh,
                          "order_date": dt.isoformat(), "promised_date": (dt + timedelta(days=lt)).isoformat(),
                          "received_date": "", "qty_ordered": base[(s, r)] * 25, "qty_received": "",
                          "unit_cost": round(unit, 2), "_arrive": dt + timedelta(days=actual)}
                    open_ships[(s, wh)].append(sh)
                    ships.append(sh)

    tables = {
        "demand.csv": (["date", "sku", "region", "units"], demand_rows),
        "inventory.csv": (["date", "sku", "warehouse", "on_hand"], inv_rows),
        "shipments.csv": (["ship_id", "supplier", "sku", "warehouse", "order_date", "promised_date", "received_date",
                           "qty_ordered", "qty_received", "unit_cost"],
                          [[x[k] for k in ("ship_id", "supplier", "sku", "warehouse", "order_date", "promised_date",
                                           "received_date", "qty_ordered", "qty_received", "unit_cost")] for x in ships]),
    }
    return tables, truth


def write(out_dir: str | Path, seed: int = 7, days: int = 120, hard: bool = False) -> list[dict]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tables, truth = generate(seed, days, hard=hard)
    for name, (header, rows) in tables.items():
        with (out / name).open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
    (out / "ground_truth.json").write_text(json.dumps(truth, indent=2))
    return truth
