# supply-chain-anomaly-agent

**Detect, investigate, explain, propose, approve.** An agent that watches supply-chain planning data (demand, inventory, purchase orders), finds anomalies with robust statistics, investigates each one with read-only tools, links downstream effects back to a root cause, and proposes actions that a human approves before anything happens.

<p align="center">
  <img src="./assets/demo-preview.png" alt="Supply-chain anomaly HTML report generated from demo run" width="100%" />
</p>

```
CSV data -> validate -> 5 detectors -> investigator agent (tools, bounded, traced)
         -> root-cause linking -> gated action proposals -> report (HTML / MD / JSON)
```

Runs on the Python standard library. No API key needed. An optional LLM narrator can rephrase findings, with every number checked against the evidence.

## What it does on the demo data

A synthetic world (8 SKUs, 3 regions, 3 suppliers, 120 days) with five anomalies hidden in it. One command finds them, investigates them, and explains how they relate:

> *Incident A002: SUP-B deliveries are running 6.2 days late vs -0.1 baseline (since 2026-04-09). It is linked to 10 downstream stockout risk(s).*

The agent noticed that stockouts in three warehouses across three SKUs all trace back to one supplier, and proposed (for human approval) escalating with the supplier, raising safety stock, expediting affected POs and qualifying an alternate source. See a full sample in [`examples/sample_output/report.html`](examples/sample_output/report.html).

| Detector | Finds | Method |
|---|---|---|
| Demand spike / drop | Demand far from the same-weekday baseline | Modified z-score (median/MAD) over 8 prior weeks |
| Stockout risk | Low cover with no *on-time* supply coming | Days of cover vs inbound promise dates; overdue POs do not count |
| Inventory residual | Stock that vanished or appeared | Books-vs-physical reconciliation |
| Supplier degradation | Deliveries getting later | Recent vs baseline lateness, z-test with variance floor |
| Price spike | Unit cost jumps | Median of previous orders |

## Quick start

```bash
git clone https://github.com/shameem1987/supply-chain-anomaly-agent.git
cd supply-chain-anomaly-agent
python -m sc_agent.cli demo          # then open out/report.html
python -m sc_agent.cli list --out out
```
**Full walkthrough with Windows PowerShell commands, using your own data, approvals, tuning and scheduling: [docs/GUIDE.md](docs/GUIDE.md).**

## Measured results (and how to read them)

Scored against the anomalies injected into the synthetic data (`python -m sc_agent.cli evaluate --seeds 8`):

| Scenario | Recall | Precision | Notes |
|---|---|---|---|
| Standard (clear anomalies, 6% noise) | **100%** (5/5, all 8 seeds) | **100%** | Demand, inventory and price events found on day 0 of the anomaly or the first affected PO; supplier slowdown flagged about 18 days after onset (it needs a window of receipts) |
| Hard (10% noise, subtle anomalies: +60% demand, 10% shrink, +12% price, +3 day delays) | **80%** | **36%** (21% to 57%) | The +12% price rise is missed because it is below the 15% alert threshold. Noisy demand produces extra false alarms |

**Be careful with these numbers.** The anomalies were injected by the same author as the detectors, so the standard result shows the pipeline works, not that it will be 100% accurate on your data. The hard scenario is closer to reality, and it shows the genuine trade-off: more sensitivity means more false alarms. Use [docs/TUNING.md](docs/TUNING.md) and a week of planner feedback to calibrate on real data.

## Design principles
- **Read-only investigation.** Tools are allow-listed by name and cannot change data.
- **Humans decide.** Actions are proposals; only approved ones are written to the dry-run outbox. Auto-approval covers named low-risk, non-financial types only.
- **Bad data is visible.** Skipped rows, duplicates and gaps are listed in the report.
- **Explainable.** Every finding carries the exact evidence and tool calls behind it.
- **Grounded language.** LLM text is discarded if it contains any number not found in the evidence.

## Layout
```
sc_agent/    config, data, synth, detectors, tools, investigator, actions, narrator, pipeline, report, evaluate, cli
docs/        GUIDE.md (step by step), DATA_SCHEMA.md, ARCHITECTURE.md, TUNING.md
examples/    sample_output/ (HTML + Markdown report from the demo)
tests/       29 tests: data validation, detectors, agent, approvals, grounding, CLI flow
```

## Limitations (read before you rely on it)
Statistical detectors flag *unusual*, not *wrong*; a planned promotion looks like a spike. One warehouse per region; no transfers or multi-echelon logic. Confidence values are ordinal heuristics, not probabilities. Value at risk is an estimate that can double count. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Tests
```bash
pip install pytest && python -m pytest -q
```
