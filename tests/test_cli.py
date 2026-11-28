import json

from sc_agent.cli import main


def test_full_cli_flow_generate_run_approve_execute(tmp_path):
    data_dir, out = tmp_path / "data", tmp_path / "out"
    assert main(["generate", "--out", str(data_dir)]) == 0
    assert main(["run", "--data", str(data_dir), "--out", str(out), "--auto-approve-low"]) == 0
    for f in ("report.html", "report.md", "findings.json", "actions.json", "anomalies.csv"):
        assert (out / f).exists(), f
    acts = json.loads((out / "actions.json").read_text())
    assert any(a["status"] == "approved" and a["risk"] == "low" for a in acts)
    pending = next(a for a in acts if a["status"] == "pending")
    assert main(["approve", pending["id"], "--out", str(out), "--by", "planner"]) == 0
    assert main(["execute", "--out", str(out)]) == 0
    assert (out / "outbox" / f"{pending['id']}.json").exists()
    after = json.loads((out / "actions.json").read_text())
    assert next(a for a in after if a["id"] == pending["id"])["decided_by"] == "planner"
    assert all(a["status"] in ("pending", "executed") for a in after)      # nothing unapproved was executed


def test_run_on_bad_data_returns_error_code(tmp_path):
    (tmp_path / "demand.csv").write_text("date,sku\n")
    assert main(["run", "--data", str(tmp_path), "--out", str(tmp_path / "o")]) == 2


def test_custom_warehouse_names_via_map(tmp_path):
    import csv, shutil
    data_dir = tmp_path / "data"
    assert main(["generate", "--out", str(data_dir)]) == 0
    mapping = {"NA": "DC-Dallas", "EU": "DC-Rotterdam", "APAC": "DC-Singapore"}
    rename = {f"WH-{k}": v for k, v in mapping.items()}
    for name, col in (("inventory.csv", "warehouse"), ("shipments.csv", "warehouse")):
        rows = list(csv.DictReader(open(data_dir / name)))
        with open(data_dir / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader()
            for r in rows:
                r[col] = rename[r[col]]; w.writerow(r)
    (tmp_path / "map.json").write_text(json.dumps(mapping))
    out = tmp_path / "out"
    assert main(["run", "--data", str(data_dir), "--out", str(out), "--warehouse-map", str(tmp_path / "map.json")]) == 0
    run = json.loads((out / "findings.json").read_text())
    assert run["totals"]["by_type"].get("inventory_residual") == 1          # reconciliation works with renamed warehouses
    assert run["incidents"]
