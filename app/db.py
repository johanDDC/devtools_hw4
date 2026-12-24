import os
from datetime import datetime
from collections.abc import AsyncIterator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models import Base, Fact

engine = create_async_engine(os.environ["DATABASE_URL"], hide_parameters=True)
Session = async_sessionmaker(engine, expire_on_commit=False)


async def init_db() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    await engine.dispose()


async def get_session() -> AsyncIterator[AsyncSession]:
    async with Session() as session:
        yield session


async def read_facts(session: AsyncSession, user_id: int) -> list[Fact]:
    result = await session.scalars(select(Fact).where(Fact.user_id == user_id).order_by(Fact.id))
    return list(result.all())


async def save_facts(session: AsyncSession, user_id: int, texts: list[str], timestamp: datetime) -> list[Fact]:
    if not texts:
        return []

    facts = [Fact(user_id=user_id, text=text, timestamp=timestamp) for text in texts]
    session.add_all(facts)
    await session.commit()
    return facts
