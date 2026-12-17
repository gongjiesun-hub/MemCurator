from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant
from app.core.errors import QuotaExceededError, RequestConflictError
from app.db.session import get_session
from app.schemas.add import AddRequest, AddResponse
from app.services.ingest.pipeline import add_messages

router = APIRouter()


@router.post("/add", response_model=AddResponse)
@router.post("/ingest", response_model=AddResponse, include_in_schema=False)
async def add(
    request: AddRequest,
    tenant_id: str = Depends(get_tenant),
    session: AsyncSession = Depends(get_session),
) -> AddResponse:
    try:
        return await add_messages(session, request, tenant_id)
    except RequestConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except QuotaExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
