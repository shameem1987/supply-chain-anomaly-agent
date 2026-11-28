"""All thresholds in one place. Override with a JSON file: --config config.json"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path


@dataclass
class Config:
    # demand
    demand_z: float = 3.5               # modified z-score threshold
    demand_min_rel_change: float = 0.30   # and at least +/-30% vs the same-weekday baseline
    demand_min_baseline_points: int = 4
    # stock cover
    min_cover_days: float = 5.0
    cover_window_days: int = 14
    # inventory reconciliation
    residual_min_abs_days_of_demand: float = 0.5
    residual_min_rel_on_hand: float = 0.05
    # supplier lateness
    supplier_recent_days: int = 21
    supplier_baseline_days: int = 90
    supplier_min_recent: int = 6
    supplier_min_baseline: int = 10
    supplier_z: float = 3.0
    supplier_min_delay_increase_days: float = 1.5
    # price
    price_min_rel_change: float = 0.15
    price_z: float = 3.5
    price_min_history: int = 5
    # severity (value at risk, in your currency)
    high_impact: float = 25_000.0
    medium_impact: float = 5_000.0
    # investigation
    max_investigated: int = 25
    max_steps_per_anomaly: int = 8

    @classmethod
    def from_json(cls, path: str | Path | None) -> "Config":
        if not path:
            return cls()
        raw = json.loads(Path(path).read_text())
        known = {f.name for f in fields(cls)}
        unknown = set(raw) - known
        if unknown:
            raise ValueError(f"unknown config keys: {sorted(unknown)}")
        return cls(**raw)

    def to_dict(self) -> dict:
        return asdict(self)
