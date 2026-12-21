"""Errors raised by the workflow store. Each has a `code` the API maps to an HTTP status."""


class WorkflowError(Exception):
    """Base of every workflow error."""

    code: str = "WORKFLOW_ERROR"


class NotFound(WorkflowError):
    code = "NOT_FOUND"


class RoleNotAllowed(WorkflowError):
    code = "ROLE_NOT_ALLOWED"


class InvalidState(WorkflowError):
    code = "INVALID_STATE"


class SecondApproverMustDiffer(WorkflowError):
    code = "SECOND_APPROVER_MUST_DIFFER"


class BooksNeedSecondPerson(WorkflowError):
    code = "BOOKS_NEED_SECOND_PERSON"


class AlreadyDecided(WorkflowError):
    code = "ALREADY_DECIDED"


class DeterminationRequired(WorkflowError):
    code = "DETERMINATION_REQUIRED"


class StaleFinding(WorkflowError):
    code = "STALE_FINDING"


class InvalidInput(WorkflowError, ValueError):
    code = "VALIDATION_ERROR"


class NotAWorkflowDatabase(WorkflowError):
    code = "NOT_A_WORKFLOW_DATABASE"


class DatabaseUnavailable(WorkflowError):
    code = "DATABASE_UNAVAILABLE"
