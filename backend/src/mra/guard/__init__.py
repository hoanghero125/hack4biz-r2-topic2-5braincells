"""Deterministic output guard (checker C1-C11, action policy, and agreement).

Implements docs/proposal/architecture.md sections 4.6 and 4.7.
"""

from mra.guard.checker import (
    Agreement,
    CheckDisposition,
    CheckIssue,
    CheckReport,
    CheckSeverity,
    agreement,
    check,
)
from mra.guard.policy import ActionPolicy, ActionRule, default_action_policy

__all__ = [
    "ActionPolicy",
    "ActionRule",
    "Agreement",
    "CheckDisposition",
    "CheckIssue",
    "CheckReport",
    "CheckSeverity",
    "agreement",
    "check",
    "default_action_policy",
]
