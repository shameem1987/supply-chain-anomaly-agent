# Architecture

```mermaid
flowchart LR
    CSV[(demand / inventory / shipments CSVs)] --> L[Loader + validation]
    L -->|issues| Q[Data quality notes]
    L --> D[Detectors]
    D -->|ranked anomalies| I[Investigator agent]
    I <-->|read-only, allow-listed| T[Toolbox]
    I --> R[Root-cause linking]
    R --> A[Action proposals]
    A --> H{Human approval}
    H -->|approved| X[Dry-run executor -> outbox/]
    I --> N[Narrator: template or grounded LLM]
    N --> P[Reports: HTML, MD, JSON, CSV]
    Q --> P
```

## Components
| Component | Responsibility | Why it is built this way |
|---|---|---|
| `data.py` | Parse, validate, index | Bad data is the #1 cause of bad alerts; it must be visible |
| `detectors.py` | Five statistical detectors | Deterministic and explainable; no training data needed |
| `tools.py` | Read-only evidence queries | The agent can only look, never change; allow-listed by name |
| `investigator.py` | Plan, act, observe, conclude, link | Every step is traced; step count is bounded |
| `actions.py` | Proposals, approval, dry-run execution | Separates "should we?" from "do it" |
| `narrator.py` | Text generation | LLM output is grounding-checked against evidence |
| `evaluate.py` | Scoring against injected truth | A detector you cannot measure is a liability |

## Detector methods
| Detector | Method |
|---|---|
| Demand spike/drop | Modified z-score (median/MAD) against the same weekday over the previous 8 weeks, with a minimum relative change |
| Stockout risk | Days of cover below threshold with no **on-time** inbound supply (overdue shipments do not count) |
| Inventory residual | Reconcile `on_hand` against `previous - demand + receipts` |
| Supplier degradation | Recent vs baseline lateness, z-test with a variance floor and minimum sample sizes |
| Price spike | Unit cost vs median of previous orders for the SKU, with a minimum relative change |

## What "agentic" means here
The loop is: plan tool calls for an anomaly, execute them within a step budget, observe results, form evidence-backed hypotheses, link related events, propose gated actions. The planner is rule-based so it is predictable, free and testable. The interface is small enough to replace with a model-driven planner while keeping the safety properties: allow-listed read-only tools, bounded steps, human approval, grounded narratives.

## Safety properties (each covered by tests)
- Tools cannot mutate data; unknown tool names are rejected.
- Actions never run unless explicitly approved; auto-approval is limited to a named list of low-risk, non-financial types.
- Anything that moves stock or money is never classed low risk.
- LLM narratives with ungrounded numbers are discarded.
- Report HTML escapes all dynamic text.

## Limitations
- Statistical detectors: they flag unusual, not necessarily wrong. A planned promotion looks like a spike.
- One warehouse per region; no transfers, returns or multi-echelon logic.
- Confidence values are ordinal heuristics, not probabilities. Value at risk is an estimate and can double count overlapping findings.
- Synthetic benchmarks show mechanics and robustness to noise. They do not predict accuracy on your data.
