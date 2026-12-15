"""AI investigation agent package.

Boundary rule (architecture.md 2.2, 4.9, 4.10): nothing in `mra.agent` may import
`mra.core.classify`, `mra.core.sizing`, or `mra.core.pipeline`. The agent reasons
from raw evidence tools only; the deterministic stand-in takes plain `StandInFacts`.
"""

from mra.agent.types import (
    ALLOWED_FINDING_REFS,
    CATALOGUE_CAUSE_CODES,
    INVESTIGATION_CAUSE_CODES,
    BilingualText,
    Confidence,
    FactEntry,
    FactRegistry,
    HumanDetermination,
    Hypothesis,
    HypothesisStatus,
    Investigation,
    InvestigationResult,
    InvestigationSource,
    InvestigationStatus,
    OwnerTeam,
    ProposedAction,
    Recipient,
    StandInFacts,
)

__all__ = [
    "ALLOWED_FINDING_REFS",
    "BilingualText",
    "CATALOGUE_CAUSE_CODES",
    "Confidence",
    "FactEntry",
    "FactRegistry",
    "HumanDetermination",
    "Hypothesis",
    "HypothesisStatus",
    "INVESTIGATION_CAUSE_CODES",
    "Investigation",
    "InvestigationResult",
    "InvestigationSource",
    "InvestigationStatus",
    "OwnerTeam",
    "ProposedAction",
    "Recipient",
    "StandInFacts",
]
