"""Shared types: severities, findings and the enumerations used by manifests."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntEnum


class Severity(IntEnum):
    INFO = 0
    WARN = 1
    HIGH = 2

    @property
    def label(self) -> str:
        return self.name.lower()

    @classmethod
    def parse(cls, value: str) -> Severity:
        try:
            return cls[value.upper()]
        except KeyError as exc:
            raise ValueError(f"unknown severity {value!r}; use info, warn or high") from exc


class Decision(Enum):
    """What the system does with its output (OCC framework 3.1, decision consequence)."""

    INFORM = "inform"
    DECIDE = "decide"
    ACTION = "action"


class Reversibility(Enum):
    REVERSIBLE = "reversible"
    HARD = "hard"
    IRREVERSIBLE = "irreversible"


class Impact(Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class Autonomy(Enum):
    """Human involvement, in the framework's own three terms."""

    IN_THE_LOOP = "in-the-loop"
    ON_THE_LOOP = "on-the-loop"
    AUTONOMOUS = "autonomous"


class DataSensitivity(Enum):
    NONE = "none"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    PERSONAL = "personal"


class Explainability(Enum):
    TRACEABLE = "traceable"
    PARTIAL = "partial"
    OPAQUE = "opaque"


class Provenance(Enum):
    IN_HOUSE = "in-house"
    FINE_TUNED = "fine-tuned"
    VENDOR_HOSTED = "vendor-hosted"


class Review(Enum):
    """Per tool: does a person approve each call before it runs?"""

    BEFORE = "before"
    NONE = "none"


@dataclass(frozen=True)
class Finding:
    code: str
    severity: Severity
    message: str
    use_case: str = ""
    event_seq: int | None = None
    action: str = ""
    evidence: dict[str, object] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        out: dict[str, object] = {
            "code": self.code,
            "severity": self.severity.label,
            "message": self.message,
        }
        if self.use_case:
            out["use_case"] = self.use_case
        if self.event_seq is not None:
            out["event_seq"] = self.event_seq
        if self.action:
            out["action"] = self.action
        if self.evidence:
            out["evidence"] = self.evidence
        return out


def worst(findings: list[Finding]) -> Severity | None:
    return max((f.severity for f in findings), default=None)
