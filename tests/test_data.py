import csv

from sc_agent import data, synth


def _write(dirpath, name, header, rows):
    with open(dirpath / name, "w", newline="") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)


def _minimal(tmp_path, demand_rows=None, ship_rows=None):
    _write(tmp_path, "demand.csv", ["date", "sku", "region", "units"], demand_rows or [["2026-01-01", "S1", "NA", 10]])
    _write(tmp_path, "inventory.csv", ["date", "sku", "warehouse", "on_hand"], [["2026-01-01", "S1", "WH-NA", 100]])
    _write(tmp_path, "shipments.csv", data.REQUIRED["shipments.csv"], ship_rows or [])


def test_valid_synthetic_dataset_loads_clean(tmp_path):
    synth.write(tmp_path)
    ds = data.load_dir(tmp_path)
    assert len(ds.demand) == 2880 and ds.issues == [] and ds.sku_supplier["SKU-004"] == "SUP-B"


def test_missing_column_is_a_clear_error(tmp_path):
    _write(tmp_path, "demand.csv", ["date", "sku", "units"], [])
    try:
        data.load_dir(tmp_path)
    except data.DataError as e:
        assert "missing columns" in str(e) and "region" in str(e)
        return
    raise AssertionError("expected DataError")


def test_missing_file_is_a_clear_error(tmp_path):
    try:
        data.load_dir(tmp_path)
    except data.DataError as e:
        assert "missing file" in str(e)
        return
    raise AssertionError


def test_bad_rows_are_skipped_and_reported_not_silent(tmp_path):
    _minimal(tmp_path, demand_rows=[["2026-01-01", "S1", "NA", 10], ["not-a-date", "S1", "NA", 5], ["2026-01-02", "S1", "NA", -4]])
    ds = data.load_dir(tmp_path)
    assert len(ds.demand) == 1
    assert any("line 3" in i for i in ds.issues) and any("negative units" in i for i in ds.issues)


def test_duplicates_removed_and_reported(tmp_path):
    _minimal(tmp_path, demand_rows=[["2026-01-01", "S1", "NA", 10], ["2026-01-01", "S1", "NA", 99]])
    ds = data.load_dir(tmp_path)
    assert len(ds.demand) == 1 and ds.demand[0]["units"] == 10
    assert any("duplicate" in i for i in ds.issues)


def test_shipment_logic_errors_rejected(tmp_path):
    ship = [["P1", "SUP", "S1", "WH-NA", "2026-01-10", "2026-01-05", "", 10, "", 5.0]]      # promised before ordered
    _minimal(tmp_path, ship_rows=ship)
    ds = data.load_dir(tmp_path)
    assert ds.shipments == [] and any("promised_date before order_date" in i for i in ds.issues)


def test_open_shipment_has_no_received_date(tmp_path):
    ship = [["P1", "SUP", "S1", "WH-NA", "2026-01-01", "2026-01-08", "", 100, "", 5.0]]
    _minimal(tmp_path, ship_rows=ship)
    assert data.load_dir(tmp_path).shipments[0]["received_date"] is None
