"""Load a CSV of old customers or bookings, and see what was set aside.

Before the live demo opens (1.13), it must accept only the bundled sample files.
"""

from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.imports.load import ImportResult, import_file, read_import
from app.imports.parse import MAX_BYTES, too_big
from app.routes.access import current_venue

router = APIRouter()

SAMPLE_DATA = Path(__file__).parents[2] / "sample_data"


async def small_body(request: Request) -> bytes:
    """The file as plain text. Stops reading as soon as it is too big."""
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BYTES:
            raise too_big()
    return bytes(body)


@router.post("/imports", status_code=201)
def create_import(
    venue_id: Annotated[UUID, Depends(current_venue)],
    body: Annotated[bytes, Depends(small_body)],
    kind: Literal["customers", "bookings"],
    file_name: Annotated[str, Query(max_length=200)] = "file.csv",
    sample: bool = False,
) -> ImportResult:
    if sample:
        path = SAMPLE_DATA / f"messy_{kind}.csv"
        return import_file(venue_id, kind, path.name, path.read_bytes())
    return import_file(venue_id, kind, file_name, body)


@router.get("/imports/{batch_id}")
def get_import(batch_id: UUID, venue_id: Annotated[UUID, Depends(current_venue)]) -> ImportResult:
    return read_import(venue_id, batch_id)
