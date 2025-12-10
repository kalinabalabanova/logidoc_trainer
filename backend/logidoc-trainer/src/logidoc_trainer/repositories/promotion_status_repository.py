"""
Promotion Status Repository for LogiDoc Trainer.
"""

from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from datetime import datetime, timezone

from ..models.promotion_status import PromotionStatus
from ..config.logging import LoggerMixin


class PromotionStatusRepository(LoggerMixin):
    """
    Repository for Promotion Status operations.
    
    Manages the flag that indicates whether there are pending
    changes for the field promotion service to process.
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def mark_pending_changes(
        self, 
        document_type: str,
        field_count: int = 1
    ) -> PromotionStatus:
        """
        Mark that a document type has pending changes for promotion.
        
        Called by the trainer after tracking custom fields.
        Uses upsert to create or update the status record.
        
        Args:
            document_type: The document type that was processed
            field_count: Number of custom fields tracked (default 1)
            
        Returns:
            Updated PromotionStatus record
        """
        try:
            # Use PostgreSQL upsert (INSERT ... ON CONFLICT DO UPDATE)
            stmt = insert(PromotionStatus).values(
                document_type=document_type,
                has_pending_changes=True,
                last_document_processed_at=datetime.now(timezone.utc),
                pending_field_count=field_count,
                updated_at=datetime.now(timezone.utc)
            ).on_conflict_do_update(
                index_elements=['document_type'],
                set_={
                    'has_pending_changes': True,
                    'last_document_processed_at': datetime.now(timezone.utc),
                    'pending_field_count': PromotionStatus.pending_field_count + field_count,
                    'updated_at': datetime.now(timezone.utc)
                }
            ).returning(PromotionStatus)
            
            result = await self.session.execute(stmt)
            status = result.scalar_one()
            
            self.logger.debug(
                "Marked pending changes",
                document_type=document_type,
                field_count=field_count,
                total_pending=status.pending_field_count
            )
            
            return status
            
        except Exception as e:
            self.logger.error(
                "Failed to mark pending changes",
                document_type=document_type,
                error=str(e)
            )
            raise
    
    async def get_types_with_pending_changes(self) -> List[str]:
        """
        Get all document types that have pending changes.
        
        Called by the promotion service to check if there's work to do.
        
        Returns:
            List of document type strings with pending changes
        """
        try:
            stmt = select(PromotionStatus.document_type).where(
                PromotionStatus.has_pending_changes == True
            )
            result = await self.session.execute(stmt)
            types = [row[0] for row in result.fetchall()]
            
            self.logger.info(
                "Retrieved types with pending changes",
                count=len(types),
                types=types
            )
            
            return types
            
        except Exception as e:
            self.logger.error("Failed to get types with pending changes", error=str(e))
            raise
    
    async def has_any_pending_changes(self) -> bool:
        """
        Quick check if any document type has pending changes.
        
        Returns:
            True if at least one document type has pending changes
        """
        try:
            stmt = select(PromotionStatus.document_type).where(
                PromotionStatus.has_pending_changes == True
            ).limit(1)
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none() is not None
            
        except Exception as e:
            self.logger.error("Failed to check pending changes", error=str(e))
            raise
    
    async def clear_pending_changes(
        self, 
        document_type: str
    ) -> Optional[PromotionStatus]:
        """
        Clear pending changes flag after promotion completes.
        
        Called by the promotion service after successfully processing
        a document type.
        
        Args:
            document_type: The document type that was promoted
            
        Returns:
            Updated PromotionStatus record
        """
        try:
            stmt = update(PromotionStatus).where(
                PromotionStatus.document_type == document_type
            ).values(
                has_pending_changes=False,
                last_promotion_run_at=datetime.now(timezone.utc),
                pending_field_count=0,
                updated_at=datetime.now(timezone.utc)
            ).returning(PromotionStatus)
            
            result = await self.session.execute(stmt)
            status = result.scalar_one_or_none()
            
            if status:
                self.logger.info(
                    "Cleared pending changes",
                    document_type=document_type
                )
            
            return status
            
        except Exception as e:
            self.logger.error(
                "Failed to clear pending changes",
                document_type=document_type,
                error=str(e)
            )
            raise
    
    async def clear_all_pending_changes(
        self, 
        document_types: List[str]
    ) -> int:
        """
        Clear pending changes for multiple document types.
        
        Args:
            document_types: List of document types to clear
            
        Returns:
            Number of records updated
        """
        if not document_types:
            return 0
            
        try:
            stmt = update(PromotionStatus).where(
                PromotionStatus.document_type.in_(document_types)
            ).values(
                has_pending_changes=False,
                last_promotion_run_at=datetime.now(timezone.utc),
                pending_field_count=0,
                updated_at=datetime.now(timezone.utc)
            )
            
            result = await self.session.execute(stmt)
            count = result.rowcount
            
            self.logger.info(
                "Cleared pending changes for multiple types",
                types=document_types,
                count=count
            )
            
            return count
            
        except Exception as e:
            self.logger.error(
                "Failed to clear pending changes",
                document_types=document_types,
                error=str(e)
            )
            raise
    
    async def get_status(self, document_type: str) -> Optional[PromotionStatus]:
        """
        Get promotion status for a specific document type.
        
        Args:
            document_type: The document type to check
            
        Returns:
            PromotionStatus record or None
        """
        try:
            stmt = select(PromotionStatus).where(
                PromotionStatus.document_type == document_type
            )
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none()
            
        except Exception as e:
            self.logger.error(
                "Failed to get promotion status",
                document_type=document_type,
                error=str(e)
            )
            raise
    
    async def get_all_statuses(self) -> List[PromotionStatus]:
        """
        Get all promotion status records.
        
        Returns:
            List of all PromotionStatus records
        """
        try:
            stmt = select(PromotionStatus).order_by(PromotionStatus.document_type)
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
            
        except Exception as e:
            self.logger.error("Failed to get all statuses", error=str(e))
            raise
