"""
PostgreSQL Database Manager (Async)
"""

import os
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from contextlib import asynccontextmanager
import logging

logger = logging.getLogger(__name__)

# Database Configuration
DATABASE_URL = os.getenv(
    'DATABASE_URL',
    'postgresql+asyncpg://postgres:mugesh@localhost:5432/trustai_db'
)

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
        Initialize database - create all tables
        """
        try:
            # Read schema file
            schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')

            with open(schema_path, 'r') as f:
                schema_sql = f.read()

            statements = self._split_sql_statements(schema_sql)

            async with self.engine.begin() as conn:
                for statement in statements:
                    if not statement.strip():
                        continue
                    try:
                        await conn.execute(text(statement))
                    except Exception as e:
                        logger.warning(f"Statement execution warning: {e}\n\n[SQL: {statement}]")

            logger.info("✓ Database schema initialized")
            return True

        except Exception as e:
            logger.error(f"Error initializing database: {e}")
            return False

    @staticmethod
    def _split_sql_statements(sql: str) -> list:
        """
        Split a SQL script into individual statements
        """
        statements = []
        current = []
        in_dollar_quote = False

        i = 0
        while i < len(sql):
            if sql[i:i+2] == '$$':
                in_dollar_quote = not in_dollar_quote
                current.append('$$')
                i += 2
                continue

            if sql[i] == ';' and not in_dollar_quote:
                stmt = ''.join(current).strip()
                if stmt:
                    statements.append(stmt)
                current = []
                i += 1
                continue

            current.append(sql[i])
            i += 1

        stmt = ''.join(current).strip()
        if stmt:
            statements.append(stmt)

        return statements
    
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
