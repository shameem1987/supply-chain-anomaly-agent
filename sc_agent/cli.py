"""python -m sc_agent.cli <command>   (see docs/GUIDE.md)"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from . import data, evaluate, synth
from .actions import ActionStore
from .config import Config
from .narrator import LLMNarrator, TemplateNarrator
from .pipeline import build_run
from .report import to_html, to_markdown


def _run(args) -> int:
    cfg = Config.from_json(args.config)
    wmap = json.loads(Path(args.warehouse_map).read_text()) if getattr(args, "warehouse_map", None) else None
    ds = data.load_dir(args.data, region_to_wh=wmap)
    narrator = LLMNarrator() if args.narrator == "llm" else TemplateNarrator()
    run, store = build_run(ds, cfg, narrator)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.auto_approve_low:
        ids = store.auto_approve_low()
        print(f"auto-approved {len(ids)} low-risk action(s): policy only covers notifications/reviews, never stock or PO changes")
    store.path = out / "actions.json"
    store.save()
    (out / "findings.json").write_text(json.dumps(run, indent=2, default=str))
    (out / "report.md").write_text(to_markdown(run))
    (out / "report.html").write_text(to_html(run, ds))
    with (out / "anomalies.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "type", "severity", "entity", "start", "end", "impact_value", "summary"])
        for x in run["findings"] + [{"anomaly": u} for u in run["uninvestigated"]]:
            a = x["anomaly"]
            w.writerow([a["id"], a["type"], a["severity"], json.dumps(a["entity"]), a["start"], a["end"], a["impact_value"], a["summary"]])
    t = run["totals"]
    print(f"\n{run['executive_summary']}\n")
    print(f"Wrote: {out/'report.html'}  {out/'report.md'}  {out/'findings.json'}  {out/'actions.json'}  {out/'anomalies.csv'}")
    if ds.issues:
        print(f"Data quality notes: {len(ds.issues)} (see report)")
    if args.narrator == "llm" and getattr(narrator, "fallbacks", 0):
        print(f"note: {narrator.fallbacks} narrative(s) failed the grounding check and used the template instead")
    return 0


def _actions(args) -> int:
    path = Path(args.out) / "actions.json"
    store = ActionStore(path)
    if not store.actions:
        print(f"no actions found in {path}")
        return 1
    if args.cmd == "list":
        for a in store.actions:
            print(f"{a.id}  {a.status:9} {a.risk:6} {a.type:26} {json.dumps(a.params)}")
        return 0
    if args.cmd in ("approve", "reject"):
        a = store.decide(args.action_id, args.cmd == "approve", who=args.by)
        store.save()
        print(f"{a.id} -> {a.status} (by {a.decided_by})")
    elif args.cmd == "execute":
        ran = store.execute_approved(Path(args.out) / "outbox")
        store.save()
        print(f"dry-run executed {len(ran)} approved action(s) -> {Path(args.out)/'outbox'}" if ran else "nothing approved to execute")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="sc_agent", description="Supply-chain anomaly detection and investigation agent")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="create a synthetic dataset with injected anomalies")
    g.add_argument("--out", default="demo_data"); g.add_argument("--seed", type=int, default=7); g.add_argument("--days", type=int, default=120)

    r = sub.add_parser("run", help="detect, investigate and write reports")
    r.add_argument("--data", required=True); r.add_argument("--out", default="out"); r.add_argument("--config")
    r.add_argument("--warehouse-map", help='JSON like {"NA": "DC-Dallas"}: which warehouse serves each demand region')
    r.add_argument("--narrator", choices=["template", "llm"], default="template")
    r.add_argument("--auto-approve-low", action="store_true")

    d = sub.add_parser("demo", help="generate data and run everything in one go")
    d.add_argument("--out", default="out")

    e = sub.add_parser("evaluate", help="score detectors against injected ground truth")
    e.add_argument("--seeds", type=int, default=5)
    e.add_argument("--hard", action="store_true", help="noisier data, subtler anomalies")

    for name in ("list", "execute"):
        s = sub.add_parser(name); s.add_argument("--out", default="out")
    for name in ("approve", "reject"):
        s = sub.add_parser(name); s.add_argument("action_id"); s.add_argument("--out", default="out"); s.add_argument("--by", default="human")

    a = p.parse_args(argv)
    if a.cmd == "generate":
        truth = synth.write(a.out, a.seed, a.days)
        print(f"wrote demo CSVs to {a.out}/ with {len(truth)} injected anomalies (ground_truth.json)")
        return 0
    if a.cmd == "demo":
        synth.write("demo_data")
        ns = argparse.Namespace(data="demo_data", out=a.out, config=None, narrator="template", auto_approve_low=False, warehouse_map=None)
        return _run(ns)
    if a.cmd == "run":
        try:
            return _run(a)
        except data.DataError as e:
            print(f"DATA ERROR: {e}", file=sys.stderr)
            return 2
    if a.cmd == "evaluate":
        res = evaluate.benchmark(list(range(1, a.seeds + 1)), hard=a.hard)
        for r_ in res["runs"]:
            print(f"seed {r_['seed']}: recall {r_['recall']:.0%} precision {r_['precision']:.0%} days-to-detect {r_['ttd']}")
        print(f"\nmean recall {res['mean_recall']:.0%}  mean precision {res['mean_precision']:.0%}  mean days to detect {res['mean_days_to_detect']:.1f}")
        return 0
    return _actions(a)


if __name__ == "__main__":
    raise SystemExit(main())
