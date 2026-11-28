import tempfile

from sc_agent import data, detectors, synth
from sc_agent.actions import ActionProposal, ActionStore
from sc_agent.config import Config
from sc_agent.investigator import investigate_all
from sc_agent.narrator import LLMNarrator, TemplateNarrator, check_grounding
from sc_agent.pipeline import build_run
from sc_agent.report import to_html, to_markdown
from sc_agent.tools import Toolbox


def _ds():
    d = tempfile.mkdtemp(); synth.write(d)
    return data.load_dir(d)


def test_toolbox_is_allow_listed():
    tb = Toolbox(_ds(), Config())
    try:
        tb.call("delete_everything")
    except ValueError as e:
        assert "allow-list" in str(e)
        return
    raise AssertionError


def test_tools_do_not_mutate_data():
    ds = _ds()
    before = (len(ds.demand), len(ds.inventory), len(ds.shipments), [dict(s) for s in ds.shipments[:3]])
    cfg = Config(); investigate_all(ds, detectors.detect_all(ds, cfg), cfg)
    assert before == (len(ds.demand), len(ds.inventory), len(ds.shipments), [dict(s) for s in ds.shipments[:3]])


def test_stockouts_are_linked_to_supplier_root_cause():
    ds, cfg = _ds(), Config()
    fs = investigate_all(ds, detectors.detect_all(ds, cfg), cfg)
    sup = next(f for f in fs if f.anomaly.type == "supplier_degradation")
    kids = [f for f in fs if f.parent == sup.anomaly.id]
    assert len(kids) >= 5
    assert all(ds.sku_supplier[k.anomaly.entity["sku"]] == "SUP-B" for k in kids)


def test_every_finding_has_trace_and_bounded_steps():
    ds, cfg = _ds(), Config(max_steps_per_anomaly=2)
    for f in investigate_all(ds, detectors.detect_all(ds, cfg), cfg):
        assert 1 <= len(f.trace) <= 2 and all("tool" in s and "facts" in s for s in f.trace)


def test_actions_risk_levels_are_sensible():
    ds, cfg = _ds(), Config()
    fs = investigate_all(ds, detectors.detect_all(ds, cfg), cfg)
    for f in fs:
        for a in f.actions:
            if a.type in ("expedite_po", "reallocate_stock", "qualify_alternate_supplier"):
                assert a.risk != "low"       # anything that moves stock or money is never low risk


def test_action_store_approval_rules(tmp_path):
    s = ActionStore(tmp_path / "a.json")
    s.actions = [ActionProposal("1", "A1", "cycle_count", {}, "r", "low"),
                 ActionProposal("2", "A1", "expedite_po", {}, "r", "medium"),
                 ActionProposal("3", "A1", "expedite_po", {}, "r", "low")]        # low risk but not auto-approvable type
    assert s.auto_approve_low() == ["1"]
    assert s.get("2").status == "pending" and s.get("3").status == "pending"
    s.decide("2", True)
    try:
        s.decide("2", False)
    except ValueError:
        pass
    else:
        raise AssertionError("double decision must fail")
    ran = s.execute_approved(tmp_path / "outbox")
    assert sorted(ran) == ["1", "2"] and (tmp_path / "outbox" / "2.json").exists()
    assert not (tmp_path / "outbox" / "3.json").exists()           # unapproved never executes


def test_action_store_round_trip(tmp_path):
    s = ActionStore(tmp_path / "a.json")
    s.actions = [ActionProposal("1", "A1", "cycle_count", {"sku": "S"}, "why", "low")]
    s.save()
    assert ActionStore(tmp_path / "a.json").get("1").params == {"sku": "S"}


def test_grounding_check():
    evidence = {"facts": ["demand 604 units vs 241 expected (+151.2%)"]}
    assert check_grounding("Demand was 604 units, about 151% above 241 expected.", evidence)[0]
    ok, bad = check_grounding("Demand was 604 units and cost 2,500,000 dollars.", evidence)
    assert not ok and bad == ["2500000"]


def test_llm_narrator_without_key_falls_back_to_template():
    import os
    os.environ.pop("ANTHROPIC_API_KEY", None)
    ds, cfg = _ds(), Config()
    f = investigate_all(ds, detectors.detect_all(ds, cfg), cfg)[0]
    assert LLMNarrator().finding(f) == TemplateNarrator().finding(f)


def test_template_narratives_are_always_grounded():
    ds, cfg = _ds(), Config()
    for f in investigate_all(ds, detectors.detect_all(ds, cfg), cfg):
        ev = {"s": f.anomaly.summary, "f": f.facts, "h": f.hypotheses, "a": [a.to_dict() for a in f.actions], "e": f.anomaly.evidence}
        ok, bad = check_grounding(TemplateNarrator().finding(f), ev)
        assert ok, (f.anomaly.id, bad)


def test_end_to_end_report_has_incident_and_is_html_safe():
    ds, cfg = _ds(), Config()
    run, store = build_run(ds, cfg, TemplateNarrator())
    assert run["incidents"] and run["incidents"][0]["root_type"] == "supplier_degradation"
    assert len(store.actions) == run["actions_summary"]["total"]
    md, html = to_markdown(run), to_html(run, ds)
    assert "Executive summary" in md and "<svg" in html
    run["executive_summary"] = "<script>alert(1)</script>"
    assert "<script>alert(1)</script>" not in to_html(run, ds)


def test_config_rejects_unknown_keys(tmp_path):
    p = tmp_path / "c.json"; p.write_text('{"demand_zz": 3}')
    try:
        Config.from_json(p)
    except ValueError as e:
        assert "demand_zz" in str(e)
        return
    raise AssertionError
