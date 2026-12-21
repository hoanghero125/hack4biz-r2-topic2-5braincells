"""Reference data: the root-cause catalogue and the rule parameters."""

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
from mra.core.params import (
    DEFAULT_CREDIT_PARAMS,
    DEFAULT_PARAMS,
    DEFAULT_RECOMMEND_PARAMS,
    Kind,
    parameter_rows,
)

router = APIRouter(prefix="/api/reference", tags=["reference"])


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
    return RuleParameterList(
        data=[
            RuleParameter(
                key=key,
                value=value,
                kind=ParameterKind.BINDING if kind == Kind.BINDING else ParameterKind.OURS,
                source=source,
            )
            for key, value, kind, source in (
                *parameter_rows(DEFAULT_PARAMS),
                *parameter_rows(DEFAULT_RECOMMEND_PARAMS),
                *parameter_rows(DEFAULT_CREDIT_PARAMS),
            )
        ]
    )
