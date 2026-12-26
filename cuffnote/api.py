"""ITEM-002 Reading service: HTTP entry point that also serves the flagging operations and the entry screen."""
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from cuffnote import flagging, patient_app, readings
from cuffnote.access import AccessControl


def utc_now():
    return datetime.now(timezone.utc)


def http_error(request: Request, error: HTTPException) -> JSONResponse:
    return JSONResponse({"message": error.detail}, error.status_code)


def create_app(access=None, clock=utc_now):
    app = FastAPI(title="CuffNote API")
    app.state.access = access or AccessControl()
    app.state.readings = readings.ReadingStore()
    app.state.flagging = flagging.FlaggingService(app.state.readings.queue, clock())
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(RequestValidationError, readings.invalid_input)
    app.include_router(readings.router)
    app.include_router(flagging.router)
    app.include_router(patient_app.router)
    return app
