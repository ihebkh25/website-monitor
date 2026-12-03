from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings

# pool_pre_ping: drop dead connections (db restart) instead of failing a request
engine = create_async_engine(get_settings().database_url.get_secret_value(), pool_pre_ping=True)
# expire_on_commit=False so objects stay readable after commit (no lazy load in async)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
