# Step-by-step guide

This guide takes you from zero to a reviewed, approved set of actions. Commands are shown for **Windows PowerShell** first, then macOS/Linux where they differ. Total time for the demo: about 5 minutes.

## What you need
- Python 3.10 or newer (`python --version`)
- Nothing else. The agent runs on the Python standard library. (`pytest` is only needed to run the tests; an API key is only needed for the optional LLM narrator.)

---

## Step 1: Get the code

```powershell
git clone https://github.com/shameem1987/supply-chain-anomaly-agent.git
cd supply-chain-anomaly-agent
```
Optional but tidy: use a virtual environment.
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
```
If PowerShell blocks the activate script, run `Set-ExecutionPolicy -Scope Process Bypass` first.

## Step 2: Run the demo (one command)

```powershell
python -m sc_agent.cli demo
```
This does three things: generates a synthetic 120-day dataset for 8 SKUs, 3 regions and 3 suppliers with **5 hidden anomalies**; runs detection and the investigating agent; and writes reports to `out/`.

You should see an executive summary ending with something like: *"... 20 anomalies detected ... Incident A002: SUP-B deliveries are running 6.2 days late ... linked to 10 downstream stockout risk(s). 22 actions proposed; 17 need human approval."*

## Step 3: Open the report

```powershell
start out\report.html          # macOS: open out/report.html   Linux: xdg-open out/report.html
```
How to read it, top to bottom:

| Section | What it tells you |
|---|---|
| **Executive summary** | Counts by severity and the top incidents, in plain language |
| **Incidents** | A root cause plus the downstream problems it explains (for example a supplier slowdown causing stockouts in several warehouses) |
| **Findings table** | Every investigated anomaly, ranked by estimated value at risk |
| **Finding cards** | A trend sparkline (shaded = anomaly window), the narrative, the **evidence the agent gathered**, and proposed actions |
| **Data quality notes** | Rows skipped, duplicates removed, gaps found. Read this before trusting results |

Other outputs in `out/`: `findings.json` (machine-readable, includes the full tool-call trace for each finding), `anomalies.csv`, `report.md`, `actions.json`.

## Step 4: Review and approve actions

The agent **proposes**; you **decide**. Nothing runs without approval.

```powershell
python -m sc_agent.cli list --out out
```
Output lists every action with an ID, status, risk and parameters, for example `ACT-004 pending medium expedite_po {"sku": "SKU-005", ...}`.

Approve or reject individually:
```powershell
python -m sc_agent.cli approve ACT-004 --out out --by "your.name"
python -m sc_agent.cli reject  ACT-007 --out out --by "your.name"
```
Then run the approved actions (a **dry run** that writes files to `out/outbox/`):
```powershell
python -m sc_agent.cli execute --out out
```
Each file in `outbox/` is the payload your integration would send to an ERP, ticketing system or email. Wiring that last step is intentionally left to you (see Step 10).

Optional: pre-approve safe, low-impact items (notifications, reviews, cycle counts) at run time:
```powershell
python -m sc_agent.cli run --data demo_data --out out --auto-approve-low
```
This never auto-approves anything that moves stock or money.

## Step 5: Run it on your own data

1. Export three CSV files (schemas in [DATA_SCHEMA.md](DATA_SCHEMA.md)) into a folder, say `my_data/`:
   `demand.csv`, `inventory.csv`, `shipments.csv`.
2. If your warehouse names are not `WH-<REGION>`, create `warehouse_map.json` saying which warehouse serves each demand region:
   ```json
   {"NA": "DC-Dallas", "EU": "DC-Rotterdam", "APAC": "DC-Singapore"}
   ```
3. Run:
   ```powershell
   python -m sc_agent.cli run --data my_data --out out_mine --warehouse-map warehouse_map.json
   ```
4. If something is wrong with a file you get a precise message (for example `shipments.csv: missing columns ['unit_cost']`). Bad rows are skipped **and listed** under *Data quality notes*.

Aim for at least **8 weeks** of history. Weekday baselines need it; the report warns you if there is less.

## Step 6: Tune the thresholds

Create `config.json` with only the values you want to change:
```json
{"demand_min_rel_change": 0.40, "min_cover_days": 7, "high_impact": 100000}
```
```powershell
python -m sc_agent.cli run --data my_data --out out_mine --config config.json
```
Unknown keys are rejected so typos do not silently do nothing. See [TUNING.md](TUNING.md) for which knob fixes which problem (too many alerts, missed alerts, severity too generous).

## Step 7: Measure how good the detectors are

```powershell
python -m sc_agent.cli evaluate --seeds 8          # clean synthetic data
python -m sc_agent.cli evaluate --seeds 8 --hard   # noisier data, subtler anomalies
```
This scores detections against the anomalies that were injected (recall, precision, days-to-detect). Read the README's results section for what the numbers do and do not mean.

## Step 8 (optional): LLM-written narratives

```powershell
pip install anthropic
$env:ANTHROPIC_API_KEY = "your-key"          # macOS/Linux: export ANTHROPIC_API_KEY=...
python -m sc_agent.cli run --data my_data --out out_mine --narrator llm
```
The model may only rephrase evidence the tools produced. Every number in its text is checked against the evidence; if any number is not grounded, that narrative falls back to the template and the CLI tells you how many fell back. The anomaly detection, root-cause linking and action proposals do **not** use the model.

## Step 9: Run it on a schedule

**Windows Task Scheduler:** create a task that runs `python -m sc_agent.cli run --data C:\data\sc --out C:\reports\sc_%DATE%` daily.
**cron (Linux/macOS):** `0 6 * * * cd /opt/sc-agent && python -m sc_agent.cli run --data /data/sc --out /reports/latest`
**GitHub Actions:** a `schedule:` workflow that checks out your data export, runs the command and uploads `out/` as an artifact.

## Step 10: Connect it to real systems (your integration work)

`execute` writes JSON files. Replace that step with a function that reads approved actions from `actions.json` and calls your ERP, ticketing or messaging API. Keep the approval gate: only act on `status == "approved"`.

## Step 11: Extend it

- **New detector:** add a function in `sc_agent/detectors.py` returning `Anomaly` objects, register it in `detect_all`, add a summary template in `SUMMARIES`, add a plan in `Investigator.plan`.
- **New tool:** add a read-only method to `Toolbox` and list it in `Toolbox.NAMES` (the allow-list).
- **Better reasoning:** the planner is rule-based by design. You can swap in a model-driven planner behind the same `plan()` and `_conclude()` interfaces; keep the allow-list and the step limit.

---

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `DATA ERROR: ... missing columns` | A CSV header does not match [DATA_SCHEMA.md](DATA_SCHEMA.md). Check spelling and case |
| Many rows "skipped" in data quality notes | Dates must be `YYYY-MM-DD`; numbers must not contain currency symbols or thousands separators |
| "less than 8 weeks of history" | Provide more history or expect weak baselines and more false alarms |
| Far too many demand alerts | Raise `demand_min_rel_change` (for example 0.40) or `demand_z` |
| Known problem not detected | Lower the relevant threshold (see TUNING.md); check the data covers the period |
| Stockout alerts everywhere | Check `min_cover_days` against your real lead times, and that `shipments.csv` includes open (not yet received) POs |
| `python` not found on Windows | Try `py -m sc_agent.cli demo` |
