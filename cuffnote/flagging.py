"""ITEM-004 Flagging service: stores limits, compares readings with them, creates flags."""
from fastapi import APIRouter, Depends, Request
from pydantic import AwareDatetime, BaseModel

from cuffnote.access import require_assigned_clinician, require_clinician, require_reader
from cuffnote.readings import Diastolic, Reading, Systolic

CYCLE_SECONDS = 30  # Time between two runs. SRS-006 permits 60 seconds for a flag.


class Limit(BaseModel):
    systolic: Systolic
    diastolic: Diastolic


DEFAULT_LIMIT = Limit(systolic=135, diastolic=85)


class Flag(BaseModel):
    reading: Reading
    createdAt: AwareDatetime


class FlaggingStatus(BaseModel):
    lastHeartbeatAt: AwareDatetime


class FlaggingService:
    def __init__(self, queue, now):
        self.queue = queue
        self.limits = {}
        self.last_heartbeat = now
        self._flags = {}  # patient -> {reading ID: flag}

    def run_once(self, now):
        """Compare all waiting readings with the limits. Runs every CYCLE_SECONDS."""
        while self.queue:
            patient_id, reading = self.queue[0]
            limit = self.limits.get(patient_id, DEFAULT_LIMIT)
            if reading.systolic >= limit.systolic or reading.diastolic >= limit.diastolic:
                # The reading ID as key prevents a second flag if a run is repeated.
                self._flags.setdefault(patient_id, {}).setdefault(
                    reading.id, Flag(reading=reading, createdAt=now))
            self.queue.pop(0)  # Last step: a reading stays in the queue if the service stops.
        self.last_heartbeat = now

    def flags(self, patient_id):
        return list(self._flags.get(patient_id, {}).values())


router = APIRouter()


@router.put("/patients/{patientId}/limit")
def set_limit(limit: Limit, request: Request,
              patient_id: str = Depends(require_assigned_clinician)) -> Limit:
    request.app.state.flagging.limits[patient_id] = limit
    return limit


@router.get("/patients/{patientId}/flags")
def list_flags(request: Request, patient_id: str = Depends(require_reader)) -> list[Flag]:
    return request.app.state.flagging.flags(patient_id)


@router.get("/flagging-status", dependencies=[Depends(require_clinician)])
def get_flagging_status(request: Request) -> FlaggingStatus:
    return FlaggingStatus(lastHeartbeatAt=request.app.state.flagging.last_heartbeat)
