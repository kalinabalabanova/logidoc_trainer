"""
Database connection management for LogiDoc Trainer.
"""

from typing import AsyncGenerator, Optional
from sqlalchemy.ext.asyncio import AsyncSession, AsyncEngine, create_async_engine, async_sessionmaker
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import text
from contextlib import asynccontextmanager

from ..config.settings import DatabaseConfig
from ..config.logging import get_logger

logger = get_logger(__name__)


class DatabaseManager:
    """
    Database connection and session management.
    
    Handles async database connections, session lifecycle, and connection pooling.
    """
    
    def __init__(self, config: DatabaseConfig):
        """
        Initialize database manager.
        
        Args:
            config: Database configuration
        """
        self.config = config
        self._engine: Optional[AsyncEngine] = None
        self._session_factory: Optional[async_sessionmaker] = None
    
    def create_engine(self) -> AsyncEngine:
        """
        Create async database engine with connection pooling.
        
        Returns:
            Configured async engine
        """
        # Convert sync URL to async URL
        async_url = self.config.url.replace("postgresql://", "postgresql+asyncpg://")
        
        engine = create_async_engine(
            async_url,
            echo=False,  # Set to True for SQL debugging
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,
            pool_recycle=3600,  # Recycle connections after 1 hour
            connect_args={
                "server_settings": {
                    "search_path": "public"
                }
            }
        )
        
        logger.info("Database engine created", url=async_url.split('@')[1])  # Log without credentials
        return engine
    
    @property
    def engine(self) -> AsyncEngine:
        """Get or create database engine."""
        if self._engine is None:
            self._engine = self.create_engine()
        return self._engine
    
    @property
    def session_factory(self) -> async_sessionmaker:
        """Get or create session factory."""
        if self._session_factory is None:
            self._session_factory = async_sessionmaker(
                bind=self.engine,
                class_=AsyncSession,
                expire_on_commit=False
            )
        return self._session_factory
    
    @asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """
        Get database session with automatic cleanup.
        
        Yields:
            Database session
            
        Raises:
            SQLAlchemyError: If database operation fails
        """
        session = self.session_factory()
        try:
            logger.debug("Database session created")
            yield session
            await session.commit()
            logger.debug("Database session committed")
        except SQLAlchemyError as e:
            await session.rollback()
            logger.error("Database session rolled back", error=str(e))
            raise
        except Exception as e:
            await session.rollback()
            logger.error("Unexpected error, session rolled back", error=str(e))
            raise
        finally:
            await session.close()
            logger.debug("Database session closed")
    
    async def health_check(self) -> bool:
        """
        Check database connectivity and schema access.
        
        Returns:
            True if database is accessible, False otherwise
        """
        try:
            async with self.get_session() as session:
                # Basic connectivity check
                await session.execute(text("SELECT 1"))
                
                # Check schema access and search path
                result = await session.execute(text("SHOW search_path"))
                search_path = result.scalar()
                logger.info("Database health check passed", search_path=search_path)
                
                # Check if we can access the public schema
                await session.execute(text("SELECT schema_name FROM information_schema.schemata WHERE schema_name = 'public'"))
                logger.info("Public schema access confirmed")
                
                return True
        except Exception as e:
            logger.error("Database health check failed", error=str(e))
            return False
    
    async def check_tables_exist(self) -> bool:
        """
        Check if required tables exist in the database.
        
        Returns:
            True if all required tables exist, False otherwise
        """
        required_tables = ['app', 'document_template', 'app_document_template', 'canonical_field', 'field_synonym', 'document', 'custom_field_frequency', 'registry_version']
        
        try:
            async with self.get_session() as session:
                for table_name in required_tables:
                    result = await session.execute(text(
                        "SELECT EXISTS (SELECT FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_name = :table_name)"
                    ), {"table_name": table_name})
                    
                    exists = result.scalar()
                    if not exists:
                        logger.error(f"Required table missing", table=table_name, schema="public")
                        return False
                    else:
                        logger.debug(f"Table found", table=table_name, schema="public")
                
                logger.info("All required tables exist", tables=required_tables)
                return True
                
        except Exception as e:
            logger.error("Failed to check table existence", error=str(e))
            return False
    
    async def close(self) -> None:
        """Close database connections."""
        if self._engine:
            await self._engine.dispose()
            logger.info("Database connections closed")


# Global database manager instance
_db_manager: Optional[DatabaseManager] = None


def initialize_database(config: DatabaseConfig) -> DatabaseManager:
    """
    Initialize global database manager.
    
    Args:
        config: Database configuration
        
    Returns:
        Database manager instance
    """
    global _db_manager
    _db_manager = DatabaseManager(config)
    return _db_manager


def get_database_manager() -> DatabaseManager:
    """
    Get global database manager instance.
    
    Returns:
        Database manager instance
        
    Raises:
        RuntimeError: If database manager not initialized
    """
    if _db_manager is None:
        raise RuntimeError("Database manager not initialized. Call initialize_database() first.")
    return _db_manager


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency function to get database session.
    
    Yields:
        Database session
    """
    db_manager = get_database_manager()
    async with db_manager.get_session() as session:
        yield session
