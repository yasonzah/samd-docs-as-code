"""ITEM-001 Patient app: serves the screen where the patient enters a reading."""
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

SCREEN = Path(__file__).with_name("entry.html")

router = APIRouter()


@router.get("/entry", include_in_schema=False)  # A page, not an operation of the API.
def entry_screen() -> FileResponse:
    return FileResponse(SCREEN, media_type="text/html")
