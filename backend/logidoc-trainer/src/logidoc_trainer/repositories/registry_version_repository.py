"""
Registry Version Repository for LogiDoc Trainer.
"""

from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from ..models.registry_version import RegistryVersion
from ..config.logging import LoggerMixin


class RegistryVersionRepository(LoggerMixin):
    """
    Repository for Registry Version operations.
    
    Manages schema versioning for the canonical registry per document type.
    """
    
    def __init__(self, session: AsyncSession, document_type: str = None):
        self.session = session
        self.document_type = document_type
    
    async def get_current_version(self, document_type: str = None) -> Optional[RegistryVersion]:
        """Get the current (latest) registry version for a document type."""
        doc_type = document_type or self.document_type
        if not doc_type:
            raise ValueError("document_type is required")
        
        try:
            stmt = select(RegistryVersion).where(
                RegistryVersion.document_type == doc_type
            ).order_by(
                RegistryVersion.version_id.desc()
            ).limit(1)
            
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none()
            
        except Exception as e:
            self.logger.error("Failed to get current version", document_type=doc_type, error=str(e))
            raise
    
    async def get_current_version_tag(self, document_type: str = None) -> str:
        """Get the current version tag string for a document type."""
        doc_type = document_type or self.document_type
        if not doc_type:
            return "v1.0"
        
        version = await self.get_current_version(doc_type)
        return version.version_tag if version else "v1.0"
    
    async def create_new_version(
        self, 
        document_type: str = None,
        description: str = None
    ) -> RegistryVersion:
        """
        Create a new registry version for a document type.
        
        Auto-increments the version number (e.g., v1.0 -> v1.1).
        """
        doc_type = document_type or self.document_type
        if not doc_type:
            raise ValueError("document_type is required")
        
        try:
            current = await self.get_current_version(doc_type)
            
            if current:
                # Parse and increment version
                current_tag = current.version_tag
                if current_tag.startswith('v'):
                    parts = current_tag[1:].split('.')
                    if len(parts) == 2:
                        major, minor = int(parts[0]), int(parts[1])
                        new_tag = f"v{major}.{minor + 1}"
                    else:
                        new_tag = f"{current_tag}.1"
                else:
                    new_tag = f"{current_tag}.1"
            else:
                new_tag = "v1.0"
            
            new_version = RegistryVersion(
                document_type=doc_type,
                version_tag=new_tag,
                description=description
            )
            self.session.add(new_version)
            await self.session.flush()
            
            self.logger.info(
                "New registry version created",
                document_type=doc_type,
                version_tag=new_tag,
                description=description
            )
            
            return new_version
            
        except Exception as e:
            self.logger.error("Failed to create new version", document_type=doc_type, error=str(e))
            raise
    
    async def get_by_tag(
        self, 
        version_tag: str,
        document_type: str = None
    ) -> Optional[RegistryVersion]:
        """Get a specific version by tag and document type."""
        doc_type = document_type or self.document_type
        if not doc_type:
            raise ValueError("document_type is required")
        
        stmt = select(RegistryVersion).where(
            RegistryVersion.version_tag == version_tag,
            RegistryVersion.document_type == doc_type
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
