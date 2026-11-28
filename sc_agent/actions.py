"""Action proposals + human approval workflow + DRY-RUN executor.

Nothing here touches a real ERP. `execute` writes a JSON file to outbox/ that your integration (API call,
ticket, email) would consume. That boundary is deliberate: the agent proposes, a human approves, a system executes.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

LOW_RISK_AUTOAPPROVABLE = {"escalate_supplier", "cycle_count", "review_contract_price", "adjust_forecast", "notify_planner"}
STATUSES = ("pending", "approved", "rejected", "executed")


@dataclass
class ActionProposal:
    id: str
    anomaly_id: str
    type: str
    params: dict
    rationale: str
    risk: str                      # low | medium | high
    status: str = "pending"
    decided_by: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class ActionStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.actions: list[ActionProposal] = []
        if self.path.exists():
            self.actions = [ActionProposal(**a) for a in json.loads(self.path.read_text())]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps([a.to_dict() for a in self.actions], indent=2))

    def get(self, action_id: str) -> ActionProposal:
        for a in self.actions:
            if a.id == action_id:
                return a
        raise KeyError(f"no such action: {action_id}")

    def auto_approve_low(self) -> list[str]:
        done = []
        for a in self.actions:
            if a.status == "pending" and a.risk == "low" and a.type in LOW_RISK_AUTOAPPROVABLE:
                a.status, a.decided_by = "approved", "policy:auto-low-risk"
                done.append(a.id)
        return done

    def decide(self, action_id: str, approve: bool, who: str = "human") -> ActionProposal:
        a = self.get(action_id)
        if a.status != "pending":
            raise ValueError(f"{action_id} is already {a.status}")
        a.status, a.decided_by = ("approved" if approve else "rejected"), who
        return a

    def execute_approved(self, outbox: str | Path) -> list[str]:
        """Dry-run: writes one JSON file per approved action. Never executes unapproved actions."""
        out = Path(outbox)
        out.mkdir(parents=True, exist_ok=True)
        ran = []
        for a in self.actions:
            if a.status == "approved":
                (out / f"{a.id}.json").write_text(json.dumps(a.to_dict(), indent=2))
                a.status = "executed"
                ran.append(a.id)
        return ran
