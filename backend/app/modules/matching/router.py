from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.modules.identity.models import User
from app.modules.matching.schemas import MatchingSearchRequest, MatchingSearchResponse
from app.modules.matching.service import search_matching_capacity

router = APIRouter(prefix="/matching", tags=["Smart Matching"])


@router.post("/search", response_model=MatchingSearchResponse)
async def search_capacity(
    payload: MatchingSearchRequest,
    user: Annotated[User, Depends(require_roles("TRADER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MatchingSearchResponse:
    return await search_matching_capacity(db, user.id, payload)
