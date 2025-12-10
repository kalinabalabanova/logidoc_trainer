"""
Custom Field Frequency Repository for LogiDoc Trainer.
"""

from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert

from ..models.custom_field_frequency import CustomFieldFrequency
from ..config.logging import LoggerMixin


class CustomFieldFrequencyRepository(LoggerMixin):
    """
    Repository for Custom Field Frequency operations.
    
    Tracks custom field usage for potential promotion to canonical.
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def increment_or_create(
        self, 
        field_name: str, 
        document_type: str
    ) -> CustomFieldFrequency:
        """
        Increment count for existing field/document_type or create new tracking entry.
        
        Args:
            field_name: The custom field name
            document_type: The document type where this field appeared
        """
        try:
            # Check if field exists for this document type
            stmt = select(CustomFieldFrequency).where(
                CustomFieldFrequency.field_name == field_name,
                CustomFieldFrequency.document_type == document_type
            )
            result = await self.session.execute(stmt)
            existing = result.scalar_one_or_none()
            
            if existing:
                # Increment count
                existing.occurrence_count += 1
                await self.session.flush()
                
                self.logger.debug(
                    "Custom field frequency updated",
                    field_name=field_name,
                    document_type=document_type,
                    count=existing.occurrence_count
                )
                return existing
            else:
                # Create new entry for this field/document_type combination
                new_entry = CustomFieldFrequency(
                    field_name=field_name,
                    document_type=document_type,
                    occurrence_count=1
                )
                self.session.add(new_entry)
                await self.session.flush()
                
                self.logger.info(
                    "New custom field tracked",
                    field_name=field_name,
                    document_type=document_type
                )
                return new_entry
                
        except Exception as e:
            self.logger.error(
                "Failed to track custom field",
                field_name=field_name,
                document_type=document_type,
                error=str(e)
            )
            raise
    
    async def get_promotion_candidates(
        self, 
        min_occurrences: int = 3
    ) -> List[CustomFieldFrequency]:
        """
        Get custom fields that are candidates for promotion to canonical.
        
        A field is a candidate if it appears >= min_occurrences times
        within the same document type.
        
        Args:
            min_occurrences: Minimum occurrences within a document type (default: 3)
        """
        try:
            stmt = select(CustomFieldFrequency).where(
                CustomFieldFrequency.occurrence_count >= min_occurrences,
                CustomFieldFrequency.promoted_to.is_(None)
            ).order_by(
                CustomFieldFrequency.document_type,
                CustomFieldFrequency.occurrence_count.desc()
            )
            
            result = await self.session.execute(stmt)
            candidates = list(result.scalars().all())
            
            self.logger.info(
                "Promotion candidates found",
                total_candidates=len(candidates),
                min_occurrences=min_occurrences
            )
            
            return candidates
            
        except Exception as e:
            self.logger.error("Failed to get promotion candidates", error=str(e))
            raise
    
    async def mark_as_promoted(
        self, 
        field_name: str, 
        document_type: str,
        canonical_key: str
    ) -> None:
        """Mark a custom field as promoted to canonical for a specific document type."""
        try:
            stmt = update(CustomFieldFrequency).where(
                CustomFieldFrequency.field_name == field_name,
                CustomFieldFrequency.document_type == document_type
            ).values(promoted_to=canonical_key)
            
            await self.session.execute(stmt)
            await self.session.flush()
            
            self.logger.info(
                "Custom field marked as promoted",
                field_name=field_name,
                document_type=document_type,
                canonical_key=canonical_key
            )
        except Exception as e:
            self.logger.error(
                "Failed to mark field as promoted",
                field_name=field_name,
                document_type=document_type,
                error=str(e)
            )
            raise
    
    async def get_all_unpromoted(self) -> List[CustomFieldFrequency]:
        """Get all custom fields that haven't been promoted."""
        stmt = select(CustomFieldFrequency).where(
            CustomFieldFrequency.promoted_to.is_(None)
        ).order_by(CustomFieldFrequency.occurrence_count.desc())
        
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
