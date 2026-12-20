"""
PostgreSQL Database Manager (Async)
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from contextlib import asynccontextmanager
import logging

logger = logging.getLogger(__name__)

# Database Configuration (M0-03: no credentials in source code).
#
# Resolved by app.config: DATABASE_URL, else POSTGRES_USER/PASSWORD/HOST/PORT/DB.
# Outside ENVIRONMENT=test a missing configuration is a hard startup failure.
def _resolve_database_url() -> str:
    from app.config import get_settings

    settings = get_settings()
    url = settings.database_url
    if url:
        return url
    if settings.ENVIRONMENT != 'test':
        raise RuntimeError(
            'Database is not configured: set DATABASE_URL (or POSTGRES_USER/'
            'POSTGRES_PASSWORD/POSTGRES_HOST/POSTGRES_DB). See .env.example.'
        )
    # Test runs only: a URL that is never connected to unless a test needs a DB.
    return f'postgresql+asyncpg://postgres@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}'


DATABASE_URL = _resolve_database_url()

if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

# Create engine
engine = create_async_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    echo=False
)

# Create session factory
SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False
)

# Base class for ORM models
Base = declarative_base()


class DatabaseManager:
    """
    Centralized database management
    """
    
    def __init__(self):
        self.engine = engine
        self.SessionLocal = SessionLocal
    
    async def init_db(self):
        """
        Bring the schema up to date with Alembic (`alembic upgrade head`).

        Safe with several replicas starting at once: env.py takes a Postgres
        advisory lock for the duration of the upgrade.
        """
        import asyncio
        from app.db.migrations import upgrade_to_head

        try:
            await asyncio.to_thread(upgrade_to_head)
            return True
        except Exception:
            logger.exception("Database migration failed")
            return False

    @asynccontextmanager
    async def get_session(self):
        """
        Get database session (context manager)
        """
        async with self.SessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception as e:
                await session.rollback()
                logger.error(f"Database error: {e}")
                raise
    
    async def execute_query(self, query: str, params: dict = None):
        """
        Execute raw SQL query
        """
        try:
            async with self.engine.begin() as conn:
                result = await conn.execute(text(query), params or {})
                return result
        except Exception as e:
            logger.error(f"Query execution error: {e}")
            raise
    
    async def fetch_one(self, query: str, params: dict = None):
        """
        Fetch single row
        """
        try:
            async with self.engine.connect() as conn:
                result = await conn.execute(text(query), params or {})
                row = result.fetchone()
                # In SQLAlchemy some versions fetchone is a coroutine, some it is not
                if hasattr(row, '__await__'):
                    row = await row
                return row
        except Exception as e:
            logger.error(f"Fetch error: {e}")
            return None
    
    async def fetch_all(self, query: str, params: dict = None):
        """
        Fetch all rows
        """
        try:
            async with self.engine.connect() as conn:
                result = await conn.execute(text(query), params or {})
                rows = result.fetchall()
                if hasattr(rows, '__await__'):
                    rows = await rows
                return rows
        except Exception as e:
            logger.error(f"Fetch error: {e}")
            return []
    
    async def check_connection(self):
        """
        Check if database is accessible
        """
        try:
            async with self.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            logger.info("✓ Database connection successful")
            return True
        except Exception as e:
            logger.error(f"✗ Database connection failed: {e}")
            return False
    
    async def close(self):
        """
        Close all connections
        """
        await self.engine.dispose()
        logger.info("Database connections closed")


# Global database manager instance
db_manager = DatabaseManager()


async def get_db():
    """
    Dependency for FastAPI routes
    """
    async with SessionLocal() as db:
        try:
            yield db
        finally:
            await db.close()
