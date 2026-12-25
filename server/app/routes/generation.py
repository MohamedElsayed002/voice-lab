from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.services.auth_service import auth_service
from app.core.dependencies import get_db
from app.schema.generation import (
    GenerationHistoryItem,
    GenerationSearchItem,
    GenerationStatus,
)
from app.exceptions.handlers import NotFoundException
from app.services.generation_history import GenerationHistoryService

router = APIRouter(prefix="/generation", tags=["generation"])


@router.get("/history", response_model=list[GenerationHistoryItem])
async def get_user_generation_history(
    user: dict[str, str | None] = Depends(auth_service.get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    user_id = user.get("id")
    if user_id is None:
        raise HTTPException(status_code=401, detail="A valid authenticated user is required")

    return await GenerationHistoryService(db).get_user_generation_history(user_id)


@router.get("/search", response_model=list[GenerationSearchItem])
async def search_generation(
    q: str = Query(min_length=2, max_length=100),
    limit: int = Query(default=10, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
):
    return await GenerationHistoryService(db).search_for_public_generation(q, limit)


@router.get("/{generation_id}", response_model=GenerationStatus)
async def generation_status(
    generation_id: str,
    user: dict[str, str | None] = Depends(auth_service.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    user_id = user.get("id")
    if user_id is None:
        raise HTTPException(status_code=401, detail="A valid authenticated user is required")
    try:
        return await GenerationHistoryService(db).generation_status(generation_id, user_id)
    except NotFoundException as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc