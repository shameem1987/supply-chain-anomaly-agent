"""Score the detectors against injected ground truth (precision, recall, time-to-detect)."""
from __future__ import annotations

import tempfile
from datetime import date, timedelta
from statistics import mean

from . import data, synth
from .config import Config
from .detectors import detect_all

PRIMARY = {"demand_spike", "demand_drop", "inventory_residual", "supplier_degradation", "price_spike"}


def _match(t: dict, a) -> bool:
    if a.type != t["type"] or any(a.entity.get(k) != v for k, v in t["entity"].items()):
        return False
    ts, te = date.fromisoformat(t["start"]), date.fromisoformat(t["end"])
    return a.end >= ts - timedelta(days=1) and a.start <= te + timedelta(days=3)


def score(found, truth: list[dict]) -> dict:
    primary = [a for a in found if a.type in PRIMARY]
    used, ttd, hits = set(), [], 0
    for t in truth:
        for i, a in enumerate(primary):
            if i not in used and _match(t, a):
                used.add(i)
                hits += 1
                ttd.append((a.start - date.fromisoformat(t["start"])).days)
                break
    return {"truth": len(truth), "found_primary": len(primary), "true_positive": hits,
            "recall": hits / len(truth) if truth else 1.0,
            "precision": hits / len(primary) if primary else 1.0,
            "mean_days_to_detect": mean(ttd) if ttd else None, "ttd": ttd}


def run_seed(seed: int, cfg: Config | None = None, hard: bool = False) -> dict:
    with tempfile.TemporaryDirectory() as d:
        truth = synth.write(d, seed=seed, hard=hard)
        ds = data.load_dir(d)
        found = detect_all(ds, cfg or Config())
    s = score(found, truth)
    s["seed"] = seed
    return s


def benchmark(seeds: list[int], cfg: Config | None = None, hard: bool = False) -> dict:
    runs = [run_seed(s, cfg, hard) for s in seeds]
    ttd = [x for r in runs for x in r["ttd"]]
    return {"seeds": seeds, "runs": runs,
            "mean_recall": mean(r["recall"] for r in runs), "mean_precision": mean(r["precision"] for r in runs),
            "mean_days_to_detect": mean(ttd) if ttd else None}
