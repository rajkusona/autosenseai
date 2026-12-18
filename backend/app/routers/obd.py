import re

from fastapi import APIRouter, HTTPException, Query

from app.schemas import DTC_PATTERN, ObdCode, ObdSearchResult
from app.services import knowledge as kb

router = APIRouter(prefix="/api/obd", tags=["obd-ii"])


@router.get("/codes", response_model=ObdSearchResult)
def search_codes(q: str | None = Query(None, max_length=100), system: str | None = Query(None, max_length=60),
                 severity: str | None = Query(None, pattern="^(low|moderate|high|critical)$"),
                 limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0)):
    total, items = kb.search_codes(q, system, severity, limit, offset)
    return ObdSearchResult(total=total, items=[ObdCode(**i) for i in items], source=kb.OBD_SOURCE)


@router.get("/systems", response_model=list[str])
def systems():
    return kb.code_systems()


@router.get("/codes/{code}", response_model=ObdCode)
def get_code(code: str):
    code = code.strip().upper()
    if not DTC_PATTERN.match(code):
        raise HTTPException(422, "Invalid OBD-II code format. Expected e.g. P0301")
    entry = kb.lookup_code(code)
    if entry is None:
        raise HTTPException(404, f"{code} is not in the local OBD-II dataset. No definition is provided rather than guessing; "
                                 "it may be manufacturer-specific.")
    return ObdCode(**entry)
