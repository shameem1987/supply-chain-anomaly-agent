from datetime import date, timedelta

from sc_agent import data, detectors, evaluate, synth
from sc_agent.config import Config


def test_modified_z_and_floor():
    assert detectors.mod_z(100, [10, 10, 10, 10], floor=1.0) > 50
    assert abs(detectors.mod_z(10, [9, 10, 11, 10], floor=0.5)) < 1
    assert detectors.mod_z(5, [5, 5, 5, 5], floor=1.0) == 0          # zero MAD does not divide by zero


def test_merge_events_groups_consecutive_days():
    d0 = date(2026, 1, 1)
    pts = [(d0 + timedelta(days=i), {}) for i in (0, 1, 2, 5, 6)]
    groups = detectors.merge_events(pts)
    assert [len(g) for g in groups] == [3, 2]


def test_all_injected_anomalies_found_on_standard_data():
    r = evaluate.run_seed(1)
    assert r["recall"] == 1.0 and r["precision"] == 1.0


def test_detection_is_deterministic():
    a = evaluate.run_seed(3); b = evaluate.run_seed(3)
    assert a == b


def test_no_anomalies_in_flat_clean_data(tmp_path):
    synth.write(tmp_path, seed=5, days=65)        # a window that ends before the first injected anomaly (day 70)
    found = detectors.detect_all(data.load_dir(tmp_path), Config())
    primary = [a for a in found if a.type in evaluate.PRIMARY]
    assert primary == []


def test_severity_follows_impact_thresholds():
    import tempfile
    d = tempfile.mkdtemp(); synth.write(d)
    found = detectors.detect_all(data.load_dir(d), Config(high_impact=1e12, medium_impact=1e12))
    assert all(a.severity == "low" for a in found)


def test_hard_mode_misses_subtle_price_change_by_design():
    r = evaluate.run_seed(1, hard=True)
    assert r["recall"] < 1.0            # +12% is below the 15% alert threshold: a documented trade-off
