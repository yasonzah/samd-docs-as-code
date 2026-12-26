"""ITEM-003 Access control: decides whether a caller can use the data of a patient."""
from dataclasses import dataclass, field

from fastapi import HTTPException, Request


@dataclass(frozen=True)
class Caller:
    id: str
    role: str  # "patient" or "clinician"


@dataclass
class AccessControl:
    """Stands in for the identity provider: maps tokens to callers."""

    tokens: dict[str, Caller] = field(default_factory=dict)
    assignments: set[tuple[str, str]] = field(default_factory=set)  # (clinician, patient)

    def is_patient(self, caller, patient_id):
        return caller.role == "patient" and caller.id == patient_id

    def is_assigned_clinician(self, caller, patient_id):
        return caller.role == "clinician" and (caller.id, patient_id) in self.assignments


def forbidden():
    return HTTPException(403, "The caller has no permission for the requested data.")


def get_caller(request: Request) -> Caller:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    caller = request.app.state.access.tokens.get(token)
    if scheme.lower() != "bearer" or caller is None:
        raise forbidden()
    return caller


def require_patient(patientId: str, request: Request) -> str:
    """Allow only the patient. Return the identifier from the token (SRS-004)."""
    caller = get_caller(request)
    if not request.app.state.access.is_patient(caller, patientId):
        raise forbidden()
    return caller.id


def require_assigned_clinician(patientId: str, request: Request) -> str:
    if not request.app.state.access.is_assigned_clinician(get_caller(request), patientId):
        raise forbidden()
    return patientId


def require_reader(patientId: str, request: Request) -> str:
    """Allow the patient and the assigned clinicians (SRS-009)."""
    access, caller = request.app.state.access, get_caller(request)
    if not (access.is_patient(caller, patientId)
            or access.is_assigned_clinician(caller, patientId)):
        raise forbidden()
    return patientId


def require_clinician(request: Request) -> Caller:
    caller = get_caller(request)
    if caller.role != "clinician":
        raise forbidden()
    return caller
