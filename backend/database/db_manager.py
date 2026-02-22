"""
PostgreSQL Database Manager
"""

import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.ext.declarative import declarative_base
from contextlib import contextmanager
import logging

logger = logging.getLogger(__name__)

# Database Configuration
DATABASE_URL = os.getenv(
    'DATABASE_URL',
    'postgresql://postgres:mugesh@localhost:5432/trustai_db'
)

# Create engine
engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    echo=False
)

# Create session factory
SessionLocal = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=engine))

# Base class for ORM models
Base = declarative_base()


class DatabaseManager:
    """
    Centralized database management
    """
    
    def __init__(self):
        self.engine = engine
        self.SessionLocal = SessionLocal
    
    def init_db(self):
        """
        Initialize database - create all tables
        """
        try:
            # Read schema file
            schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')

            with open(schema_path, 'r') as f:
                schema_sql = f.read()

            # Split SQL into individual statements, respecting dollar-quoted blocks ($$...$$)
            # which are used by PostgreSQL for function bodies and must NOT be split on ';'
            statements = self._split_sql_statements(schema_sql)

            with self.engine.connect() as conn:
                for statement in statements:
                    if not statement.strip():
                        continue
                    try:
                        conn.execute(text(statement))
                        conn.commit()
                    except Exception as e:
                        conn.rollback()  # clear the aborted-transaction state
                        logger.warning(f"Statement execution warning: {e}\n\n[SQL: {statement}]")

            logger.info("✓ Database schema initialized")
            return True

        except Exception as e:
            logger.error(f"Error initializing database: {e}")
            return False

    @staticmethod
    def _split_sql_statements(sql: str) -> list:
        """
        Split a SQL script into individual statements, correctly handling
        PostgreSQL dollar-quoted strings ($$...$$) so that semicolons inside
        function bodies are not treated as statement terminators.
        """
        statements = []
        current = []
        in_dollar_quote = False

        i = 0
        while i < len(sql):
            # Detect start/end of $$ dollar-quote block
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

        # Catch any trailing statement without a final semicolon
        stmt = ''.join(current).strip()
        if stmt:
            statements.append(stmt)

        return statements
    
    @contextmanager
    def get_session(self):
        """
        Get database session (context manager)
        
        Usage:
            with db_manager.get_session() as session:
                session.query(...)
        """
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            session.close()
    
    def execute_query(self, query: str, params: dict = None):
        """
        Execute raw SQL query
        """
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(query), params or {})
                conn.commit()
                return result
        except Exception as e:
            logger.error(f"Query execution error: {e}")
            raise
    
    def fetch_one(self, query: str, params: dict = None):
        """
        Fetch single row
        """
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(query), params or {})
                return result.fetchone()
        except Exception as e:
            logger.error(f"Fetch error: {e}")
            return None
    
    def fetch_all(self, query: str, params: dict = None):
        """
        Fetch all rows
        """
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(query), params or {})
                return result.fetchall()
        except Exception as e:
            logger.error(f"Fetch error: {e}")
            return []
    
    def check_connection(self):
        """
        Check if database is accessible
        """
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("✓ Database connection successful")
            return True
        except Exception as e:
            logger.error(f"✗ Database connection failed: {e}")
            return False
    
    def close(self):
        """
        Close all connections
        """
        self.SessionLocal.remove()
        self.engine.dispose()
        logger.info("Database connections closed")


# Global database manager instance
db_manager = DatabaseManager()


def get_db():
    """
    Dependency for FastAPI routes
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
