"""
App Repository for LogiDoc Trainer.
"""

from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..models.app import App
from ..config.logging import LoggerMixin


class AppRepository(LoggerMixin):
    """
    Repository for App operations.
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def get_by_name(self, app_name: str) -> Optional[App]:
        """Get app by name."""
        try:
            stmt = select(App).where(App.app_name == app_name)
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            self.logger.error("Failed to get app by name", app_name=app_name, error=str(e))
            raise
    
    async def get_by_api_key(self, api_key: str) -> Optional[App]:
        """Get app by API key."""
        try:
            stmt = select(App).where(App.api_key == api_key)
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            self.logger.error("Failed to get app by API key", error=str(e))
            raise
    
    async def create(self, app_name: str, api_key: str, description: str = None) -> App:
        """Create a new app."""
        try:
            app = App(
                app_name=app_name,
                api_key=api_key,
                description=description,
                is_enabled=True
            )
            self.session.add(app)
            await self.session.flush()
            
            self.logger.info("App created", app_name=app_name, app_id=str(app.app_id))
            return app
        except IntegrityError as e:
            await self.session.rollback()
            self.logger.warning("App already exists", app_name=app_name, error=str(e))
            raise
    
    async def get_or_create(self, app_name: str, api_key: str = None) -> tuple[App, bool]:
        """Get existing app or create new one."""
        app = await self.get_by_name(app_name)
        if app:
            return app, False
        
        if not api_key:
            import secrets
            api_key = f"APIKEY_{secrets.token_hex(16)}"
        
        created_app = await self.create(app_name, api_key)
        return created_app, True
    
    async def list_all(self) -> List[App]:
        """Get all apps."""
        stmt = select(App).order_by(App.app_name)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
