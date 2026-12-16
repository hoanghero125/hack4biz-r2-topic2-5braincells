"""Reference data: the root-cause catalogue and the rule parameters."""

from dataclasses import fields

from fastapi import APIRouter

from mra.api.deps import StateDep, UserDep
from mra.api.errors import error_responses
from mra.api.sample_data import ROOT_CAUSES
from mra.api.schemas import (
    ParameterKind,
    RootCause,
    RootCauseList,
    RuleParameter,
    RuleParameterList,
)
from mra.core.params import DEFAULT_PARAMS, Kind

router = APIRouter(prefix="/api/reference", tags=["reference"])


def _text(value: object) -> str:
    if isinstance(value, frozenset):
        return ", ".join(sorted(str(item) for item in value))
    return str(value)


@router.get("/root-causes", response_model=RootCauseList, responses=error_responses(401))
def list_root_causes(user: UserDep, state: StateDep) -> RootCauseList:
    """The loaded package's catalogue in ENGINE mode; the sample's own codes otherwise."""
    if state.dataset is None:
        return RootCauseList(data=list(ROOT_CAUSES))
    return RootCauseList(
        data=[
            RootCause(
                code=row.root_cause_code,
                name_vi=row.name_vi,
                name_en=None,
                is_exception=row.is_exception,
                difficulty=row.difficulty,
                loss_stage=row.loss_stage,
                default_owner=row.default_owner,
            )
            for row in state.dataset.reference.root_causes
        ]
    )


@router.get("/rules", response_model=RuleParameterList, responses=error_responses(401))
def list_rules(user: UserDep) -> RuleParameterList:
    parameters = [
        (field.name, getattr(DEFAULT_PARAMS, field.name)) for field in fields(DEFAULT_PARAMS)
    ]
    return RuleParameterList(
        data=[
            RuleParameter(
                key=name,
                value=_text(param.value),
                kind=ParameterKind.BINDING if param.kind == Kind.BINDING else ParameterKind.OURS,
                source=param.source,
            )
            for name, param in parameters
        ]
    )
