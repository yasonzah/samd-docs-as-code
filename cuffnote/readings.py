"""ITEM-002 Reading service: checks, stores, and returns readings."""
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, Field

from cuffnote.access import require_patient, require_reader

SYSTOLIC_RANGE = (50, 300)
DIASTOLIC_RANGE = (30, 200)
PERMITTED = {
    "systolic": "{} to {} mmHg".format(*SYSTOLIC_RANGE),
    "diastolic": "{} to {} mmHg".format(*DIASTOLIC_RANGE),
    "unit": "mmHg",
}
OUT_OF_RANGE = {"greater_than_equal", "less_than_equal", "literal_error"}

Systolic = Annotated[int, Field(strict=True, ge=SYSTOLIC_RANGE[0], le=SYSTOLIC_RANGE[1])]
Diastolic = Annotated[int, Field(strict=True, ge=DIASTOLIC_RANGE[0], le=DIASTOLIC_RANGE[1])]


class ReadingInput(BaseModel):
    systolic: Systolic
    diastolic: Diastolic
    unit: Literal["mmHg"]
    measuredAt: AwareDatetime


class Reading(ReadingInput):
    id: str


class ReadingStore:
    def __init__(self):
        self._by_patient = {}
        self.queue = []  # (patient, reading), read by the flagging service

    def add(self, patient_id, reading):
        self._by_patient.setdefault(patient_id, []).append(reading)
        self.queue.append((patient_id, reading))

    def newest_first(self, patient_id):
        return sorted(self._by_patient.get(patient_id, []),
                      key=lambda reading: reading.measuredAt, reverse=True)


router = APIRouter()


@router.post("/patients/{patientId}/readings", status_code=201)
def create_reading(body: ReadingInput, request: Request,
                   patient_id: str = Depends(require_patient)) -> Reading:
    reading = Reading(id=str(uuid4()), **body.model_dump())
    request.app.state.readings.add(patient_id, reading)
    return reading


@router.get("/patients/{patientId}/readings")
def list_readings(request: Request, patient_id: str = Depends(require_reader)) -> list[Reading]:
    return request.app.state.readings.newest_first(patient_id)


def invalid_input(request: Request, error: RequestValidationError) -> JSONResponse:
    """Name the rejected field: 400 if it is missing or malformed, 422 if out of range."""
    # A malformed field comes first, because the reading is then incomplete.
    first = min(error.errors(), key=lambda e: e["type"] in OUT_OF_RANGE)
    field = str(first["loc"][-1])
    if first["type"] not in OUT_OF_RANGE:
        return JSONResponse({"message": f"{field}: {first['msg']}", "field": field}, 400)
    permitted = PERMITTED[field]
    return JSONResponse({"message": f"The {field} value is not permitted. Permitted: {permitted}.",
                         "field": field, "permittedRange": permitted}, 422)
