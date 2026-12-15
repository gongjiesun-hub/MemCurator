from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant
from app.db.session import get_session
from app.schemas.search import SearchRequest, SearchResponse
from app.services.recall.pipeline import run_search

router = APIRouter()


@router.post("/search", response_model=SearchResponse)
@router.post("/recall", response_model=SearchResponse, include_in_schema=False)
async def search(
    request: SearchRequest,
    tenant_id: str = Depends(get_tenant),
    session: AsyncSession = Depends(get_session),
) -> SearchResponse:
    return await run_search(session, request, tenant_id)
