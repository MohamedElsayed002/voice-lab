
from typing import Any, Generic, TypeVar

from sqlalchemy import select 
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base

from app.exceptions.handlers import NotFoundException

ModelT = TypeVar("ModelT",bound=Base)

class BaseRepository(Generic[ModelT]):

    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, obj_id: int) -> ModelT | None:
        return await self.session.get(self.model, obj_id)

    async def get_by_id_or_raise(self, obj_id: int, label: str | None = None) -> ModelT:

        obj = await self.session.get(self.model, obj_id)

        if obj is None:
            name = label or self.model.__name__
            raise NotFoundException(f"{name} not found {obj_id}")

        return obj

    async def list_all(self, limit: int = 20, offset: int = 0) -> list[ModelT]:
        result = await self.session.execute(
            select(self.model).limit(limit).offset(offset)
        )

        return list(result.scalars().all())

    async def add(self, obj: ModelT) -> ModelT:
        self.session.add(obj)

    async def delete(self, obj: ModelT) -> None:
        await self.session.delete(obj)

    async def flush(self) -> None:
        await self.session.flush()

    async def refresh(self, obj: ModelT) -> None:
        await self.session.refresh(obj)

    async def filter_by(self, **kwargs: Any) -> list[ModelT]:
        conditions = [getattr(self.model,k) == v for k, v in kwargs.items()]
        result = await self.session.execute(select(self.model).where(*conditions))
        return list(result.scalars().all())

    async def first_where(self, **kwargs: Any) -> ModelT | None:
        conditions = [getattr(self.model, k) == v for k,v in kwargs.items()]
        result = await self.session.execute(select(self.model).where(*conditions).limit(1))
        return result.scalars().first()