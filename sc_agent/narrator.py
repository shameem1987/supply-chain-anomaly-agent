"""Turn structured findings into readable text.

Design rule: the LLM (if used) may only REPHRASE facts the tools produced. Every number in its output is
checked against the evidence; if anything is not grounded the narrative falls back to the template.
"""
from __future__ import annotations

import json
import os
import re

_NUM = re.compile(r"\d[\d,]*\.?\d*")


def _norm(tok: str) -> str:
    t = tok.replace(",", "").rstrip(".")
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    return t


def numbers_in(text: str) -> set[str]:
    return {_norm(m) for m in _NUM.findall(text)}


def allowed_numbers(*sources) -> set[str]:
    """Numbers appearing in evidence, plus their rounded forms (151.2 also allows 151)."""
    out: set[str] = set()
    for src in sources:
        for tok in numbers_in(json.dumps(src, default=str)):
            out.add(tok)
            try:
                x = float(tok)
                out.update({_norm(str(round(x))), _norm(f"{x:.1f}"), _norm(f"{x:.2f}")})
            except ValueError:
                pass
    return out


def check_grounding(text: str, *sources) -> tuple[bool, list[str]]:
    bad = sorted(numbers_in(text) - allowed_numbers(*sources))
    return (not bad), bad


def template_finding(f) -> str:
    a = f.anomaly
    top = f.hypotheses[0]["statement"] if f.hypotheses else "No hypothesis could be formed from the available data."
    acts = "; ".join(f"{x.type.replace('_', ' ')} ({x.risk} risk)" for x in f.actions) or "no action proposed"
    return f"{a.summary} {top} Suggested next steps: {acts}."


def template_executive(run: dict) -> str:
    t = run["totals"]
    parts = [f"Reviewed {run['meta']['date_start']} to {run['meta']['date_end']}: {t['anomalies']} anomalies detected "
             f"({t['high']} high, {t['medium']} medium, {t['low']} low severity)."]
    for inc in run["incidents"][:3]:
        parts.append(f"Incident {inc['root_id']}: {inc['root_summary']} It is linked to {len(inc['child_ids'])} downstream stockout risk(s).")
    pend = run["actions_summary"]
    parts.append(f"{pend['total']} action(s) proposed; {pend['needs_approval']} need human approval.")
    return " ".join(parts)


class LLMNarrator:
    """Optional. Needs ANTHROPIC_API_KEY. Output is grounding-checked; failures fall back to the template."""

    def __init__(self, model: str | None = None) -> None:
        self.model = model or os.getenv("NARRATOR_MODEL", "claude-sonnet-5-5")
        self.client = None
        if os.getenv("ANTHROPIC_API_KEY"):
            import anthropic
            self.client = anthropic.Anthropic()
        self.fallbacks = 0

    def finding(self, f) -> str:
        base = template_finding(f)
        if self.client is None:
            return base
        evidence = {"summary": f.anomaly.summary, "facts": f.facts, "hypotheses": f.hypotheses,
                    "actions": [a.to_dict() for a in f.actions], "evidence": f.anomaly.evidence}
        prompt = ("You are a supply-chain analyst. Write 2-3 plain sentences for a planning manager using ONLY the JSON below. "
                  "Do not introduce any number, date or name that is not in the JSON. Do not speculate beyond the hypotheses.\n\n"
                  + json.dumps(evidence, default=str))
        try:
            r = self.client.messages.create(model=self.model, max_tokens=300, messages=[{"role": "user", "content": prompt}])
            text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text").strip()
        except Exception:  # noqa: BLE001  network/API problems must never break the report
            self.fallbacks += 1
            return base
        ok, _bad = check_grounding(text, evidence)
        if not ok:
            self.fallbacks += 1
            return base
        return text

    def executive(self, run: dict) -> str:
        return template_executive(run)      # executive summary stays template-based: it is cheap, exact and auditable


class TemplateNarrator:
    fallbacks = 0

    def finding(self, f) -> str:
        return template_finding(f)

    def executive(self, run: dict) -> str:
        return template_executive(run)
