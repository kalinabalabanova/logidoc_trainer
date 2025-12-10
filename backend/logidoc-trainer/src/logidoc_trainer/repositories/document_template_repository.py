"""
Document Template Repository for LogiDoc Trainer.
"""

from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..models.document_template import DocumentTemplate
from ..config.logging import LoggerMixin


class DocumentTemplateRepository(LoggerMixin):
    """
    Repository for Document Template operations.
    """
    
    # Field name patterns for type inference
    DATE_FIELD_PATTERNS = ('date', '_date', 'created', 'updated', 'timestamp', '_at', 'deadline', 'due', 'expiry', 'birth')
    TEXT_FIELD_PATTERNS = ('description', 'notes', 'comment', 'summary', 'content', 'body', 'text', 'details', 'remarks')
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    def _is_metadata_wrapper(self, value: Any) -> bool:
        """
        Check if a dict is a metadata wrapper (has 'value' key with metadata).
        
        Metadata wrappers look like: {"value": "...", "data_type": "...", "confidence": 0.9}
        """
        if not isinstance(value, dict):
            return False
        return 'value' in value and isinstance(value.get('value'), (str, int, float, bool, type(None)))
    
    def _infer_field_schema(self, field_name: str, value: Any) -> Dict[str, Any]:
        """
        Infer field schema from field name and value.
        
        For nested objects, returns schema with nested field definitions.
        For simple values, returns basic schema with data_type.
        
        Returns dict with: name, data_type, and optionally nested_fields
        """
        import re
        
        # Check if value is a metadata wrapper (e.g., {"value": "...", "confidence": 0.9})
        if self._is_metadata_wrapper(value):
            return {
                "name": field_name,
                "data_type": self._infer_data_type_simple(field_name, value.get('value'))
            }
        
        # Check if value is a nested object (dict with sub-fields)
        if isinstance(value, dict) and value:
            # This is a nested object - each key is a sub-field
            # Sub-fields may be metadata wrappers or further nested objects
            nested_fields = {}
            for sub_key, sub_value in value.items():
                nested_fields[sub_key] = self._infer_field_schema(sub_key, sub_value)
            
            return {
                "name": field_name,
                "data_type": "object",
                "nested_fields": nested_fields
            }
        
        # Simple value - use basic type inference
        return {
            "name": field_name,
            "data_type": self._infer_data_type_simple(field_name, value)
        }
    
    def _infer_data_type_simple(self, field_name: str, value: Any) -> str:
        """
        Infer simple data type from field name and value.
        
        Returns one of: string, text, number, boolean, date, datetime, array
        """
        import re
        
        field_lower = field_name.lower()
        
        # Check by value type first
        if value is not None:
            if isinstance(value, bool):
                return "boolean"
            if isinstance(value, (int, float)):
                return "number"
            if isinstance(value, list):
                return "array"
            if isinstance(value, dict):
                return "object"
            if isinstance(value, str):
                # Check for date/datetime patterns in string value
                if re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}', value):
                    return "datetime"
                if re.match(r'^\d{4}-\d{2}-\d{2}$', value):
                    return "date"
                if re.match(r'^\d{1,2}/\d{1,2}/\d{2,4}$', value):
                    return "date"
                # Long text (>200 chars) -> text type
                if len(value) > 200:
                    return "text"
        
        # Infer by field name patterns
        if any(pattern in field_lower for pattern in self.DATE_FIELD_PATTERNS):
            return "date"
        if any(pattern in field_lower for pattern in self.TEXT_FIELD_PATTERNS):
            return "text"
        
        # Default to string
        return "string"
    
    def _infer_data_type(self, field_name: str, value: Any) -> str:
        """
        Infer data type from field name and value (backward compatible).
        For nested objects, returns 'object'.
        """
        return self._infer_data_type_simple(field_name, value)
    
    async def get_by_document_type(self, document_type: str) -> Optional[DocumentTemplate]:
        """Get template by document type."""
        try:
            stmt = select(DocumentTemplate).where(
                DocumentTemplate.document_type == document_type
            )
            result = await self.session.execute(stmt)
            template = result.scalar_one_or_none()
            
            if template:
                self.logger.info(
                    "Template found",
                    document_type=document_type,
                    template_id=str(template.template_id)
                )
            
            return template
        except Exception as e:
            self.logger.error("Failed to get template", document_type=document_type, error=str(e))
            raise
    
    async def create(
        self, 
        document_type: str, 
        document_schema: Dict[str, Any],
        tags: List[str] = None,
        draft: bool = False
    ) -> DocumentTemplate:
        """Create a new document template."""
        try:
            template = DocumentTemplate(
                document_type=document_type,
                document_schema=document_schema,
                tags=tags or [],
                draft=draft
            )
            self.session.add(template)
            await self.session.flush()
            
            self.logger.info(
                "Template created",
                document_type=document_type,
                template_id=str(template.template_id)
            )
            return template
        except IntegrityError as e:
            await self.session.rollback()
            self.logger.warning("Template creation failed", document_type=document_type, error=str(e))
            raise
    
    async def get_or_create(
        self, 
        document_type: str, 
        document_schema: Dict[str, Any] = None
    ) -> tuple[DocumentTemplate, bool]:
        """Get existing template or create new one."""
        template = await self.get_by_document_type(document_type)
        if template:
            return template, False
        
        # Create default schema if not provided
        if document_schema is None:
            document_schema = {
                "sections": {
                    "core_fields": [],
                    "custom_fields": []
                },
                "mandatory_fields": []
            }
        
        created_template = await self.create(document_type, document_schema)
        return created_template, True
    
    async def update_schema(
        self, 
        template_id: str, 
        document_schema: Dict[str, Any]
    ) -> DocumentTemplate:
        """Update template schema."""
        from uuid import UUID
        try:
            stmt = select(DocumentTemplate).where(
                DocumentTemplate.template_id == UUID(template_id)
            )
            result = await self.session.execute(stmt)
            template = result.scalar_one_or_none()
            
            if template:
                template.document_schema = document_schema
                await self.session.flush()
                self.logger.info("Template schema updated", template_id=template_id)
            
            return template
        except Exception as e:
            self.logger.error("Failed to update template schema", template_id=template_id, error=str(e))
            raise
    
    async def list_all(self) -> List[DocumentTemplate]:
        """Get all templates."""
        stmt = select(DocumentTemplate).order_by(DocumentTemplate.document_type)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def get_base_template(self) -> Optional[DocumentTemplate]:
        """Get the base_document template for inheritance."""
        return await self.get_by_document_type('base_document')
    
    async def add_custom_fields_to_schema(
        self,
        template_id: str,
        new_custom_fields: List[str],
        field_metadata: Dict[str, Any] = None
    ) -> DocumentTemplate:
        """
        Add new custom fields to template's schema (Step 7: Template Auto-Enrichment).
        
        Args:
            template_id: Template to update
            new_custom_fields: List of new custom field names to add
            field_metadata: Optional dict of field_name -> metadata (value, data_type, etc.)
        """
        from uuid import UUID
        try:
            stmt = select(DocumentTemplate).where(
                DocumentTemplate.template_id == UUID(template_id)
            )
            result = await self.session.execute(stmt)
            template = result.scalar_one_or_none()
            
            if not template:
                self.logger.warning("Template not found for enrichment", template_id=template_id)
                return None
            
            # Get current schema
            schema = dict(template.document_schema or {})
            sections = dict(schema.get('sections', {}))
            
            # custom_fields can be a list of strings or a dict of field_name -> field_info
            raw_custom = sections.get('custom_fields', {})
            if isinstance(raw_custom, list):
                # Convert list of field names to dict format
                current_custom = {f: {"name": f} for f in raw_custom}
            elif isinstance(raw_custom, dict):
                current_custom = dict(raw_custom)
            else:
                current_custom = {}
            
            # Add new fields that don't already exist
            # NOTE: Template stores field structure (name, data_type, nested_fields for objects)
            # NOT actual data values - data values are stored in the document table
            added_fields = []
            for field in new_custom_fields:
                if field not in current_custom:
                    # Store field structure - use _infer_field_schema for nested object support
                    if field_metadata and field in field_metadata:
                        field_value = field_metadata[field]
                        current_custom[field] = self._infer_field_schema(field, field_value)
                    else:
                        current_custom[field] = {
                            "name": field,
                            "data_type": "string"
                        }
                    added_fields.append(field)
            
            if added_fields or new_custom_fields:
                # Update schema
                sections['custom_fields'] = current_custom
                schema['sections'] = sections
                template.document_schema = schema
                await self.session.flush()
                
                self.logger.info(
                    "Template enriched with custom fields",
                    template_id=template_id,
                    document_type=template.document_type,
                    added_fields=added_fields,
                    total_custom_fields=len(current_custom)
                )
            
            return template
            
        except Exception as e:
            self.logger.error(
                "Failed to enrich template",
                template_id=template_id,
                error=str(e)
            )
            raise
    
    async def add_core_fields_to_schema(
        self,
        template_id: str,
        core_fields: List[str],
        field_metadata: Dict[str, Any] = None
    ) -> DocumentTemplate:
        """
        Add canonical/core fields to template's schema.
        
        Args:
            template_id: Template to update
            core_fields: List of core field names to add
            field_metadata: Optional dict of field_name -> metadata
        """
        from uuid import UUID
        try:
            stmt = select(DocumentTemplate).where(
                DocumentTemplate.template_id == UUID(template_id)
            )
            result = await self.session.execute(stmt)
            template = result.scalar_one_or_none()
            
            if not template:
                return None
            
            # Get current schema
            schema = dict(template.document_schema or {})
            sections = dict(schema.get('sections', {}))
            
            # core_fields can be a list of strings or a dict of field_name -> field_info
            raw_core = sections.get('core_fields', {})
            if isinstance(raw_core, list):
                # Convert list of field names to dict format
                current_core = {f: {"name": f} for f in raw_core}
            elif isinstance(raw_core, dict):
                current_core = dict(raw_core)
            else:
                current_core = {}
            
            # NOTE: Template stores only field structure (name, data_type)
            # NOT actual data values - data values are stored in the document table
            added_fields = []
            for field in core_fields:
                if field not in current_core:
                    # Store field structure without data values
                    if field_metadata and field in field_metadata:
                        field_info = field_metadata[field]
                        if isinstance(field_info, dict):
                            current_core[field] = {
                                "name": field,
                                "data_type": field_info.get("data_type", self._infer_data_type(field, field_info.get("value")))
                            }
                        else:
                            current_core[field] = {
                                "name": field,
                                "data_type": self._infer_data_type(field, field_info)
                            }
                    else:
                        current_core[field] = {"name": field, "data_type": self._infer_data_type(field, None)}
                    added_fields.append(field)
            
            if added_fields or core_fields:
                sections['core_fields'] = current_core
                schema['sections'] = sections
                template.document_schema = schema
                await self.session.flush()
                
                if added_fields:
                    self.logger.info(
                        "Template enriched with core fields",
                        template_id=template_id,
                        added_fields=added_fields
                    )
            
            return template
            
        except Exception as e:
            self.logger.error("Failed to add core fields", template_id=template_id, error=str(e))
            raise
    
    async def create_sub_template(
        self,
        document_type: str,
        base_template_id: str,
        additional_schema: Dict[str, Any] = None
    ) -> DocumentTemplate:
        """
        Create a sub-template that inherits from a base template (Step 4).
        
        Args:
            document_type: New document type name
            base_template_id: ID of the parent template
            additional_schema: Additional schema elements for this sub-type
        """
        from uuid import UUID
        try:
            # Get base template
            stmt = select(DocumentTemplate).where(
                DocumentTemplate.template_id == UUID(base_template_id)
            )
            result = await self.session.execute(stmt)
            base = result.scalar_one_or_none()
            
            if not base:
                raise ValueError(f"Base template {base_template_id} not found")
            
            # Clone base schema and merge with additional
            new_schema = dict(base.document_schema or {})
            
            if additional_schema:
                # Merge sections
                if 'sections' in additional_schema:
                    base_sections = new_schema.get('sections', {})
                    for section, fields in additional_schema['sections'].items():
                        if section in base_sections:
                            # Extend existing section
                            base_sections[section] = list(set(base_sections[section] + fields))
                        else:
                            base_sections[section] = fields
                    new_schema['sections'] = base_sections
            
            # Create sub-template
            sub_template = await self.create(
                document_type=document_type,
                document_schema=new_schema,
                tags=list(base.tags or []) + [document_type]
            )
            
            self.logger.info(
                "Sub-template created",
                document_type=document_type,
                parent_type=base.document_type,
                template_id=str(sub_template.template_id)
            )
            
            return sub_template
            
        except Exception as e:
            self.logger.error(
                "Failed to create sub-template",
                document_type=document_type,
                error=str(e)
            )
            raise
    
    async def promote_field_in_schema(
        self,
        document_type: str,
        field_name: str,
        canonical_key: str
    ) -> Optional[DocumentTemplate]:
        """
        Promote a field from custom_fields to core_fields in template schema.
        
        Step 9 from Main flow: Update templates after field promotion.
        
        Args:
            document_type: Document type to update
            field_name: Original custom field name
            canonical_key: New canonical key
        """
        try:
            template = await self.get_by_document_type(document_type)
            if not template:
                self.logger.warning(
                    "Template not found for promotion update",
                    document_type=document_type
                )
                return None
            
            schema = dict(template.document_schema or {})
            sections = dict(schema.get('sections', {}))
            
            # Get current custom_fields and core_fields
            custom_fields = dict(sections.get('custom_fields', {}))
            if isinstance(custom_fields, list):
                custom_fields = {f: {"name": f} for f in custom_fields}
            
            core_fields = dict(sections.get('core_fields', {}))
            if isinstance(core_fields, list):
                core_fields = {f: {"name": f} for f in core_fields}
            
            # Check if field exists in custom_fields
            if field_name not in custom_fields:
                self.logger.debug(
                    "Field not in custom_fields, skipping",
                    document_type=document_type,
                    field_name=field_name
                )
                return template
            
            # Move field from custom_fields to core_fields
            field_data = custom_fields.pop(field_name)
            
            # Add to core_fields with canonical key
            # Include data_type from original field, default to 'string' if not present
            core_fields[canonical_key] = {
                "name": canonical_key,
                "data_type": field_data.get("data_type", "string"),
                "promoted_from": field_name
            }
            
            # Update schema
            sections['custom_fields'] = custom_fields
            sections['core_fields'] = core_fields
            schema['sections'] = sections
            template.document_schema = schema
            
            await self.session.flush()
            
            self.logger.info(
                "Field promoted in template schema",
                document_type=document_type,
                field_name=field_name,
                canonical_key=canonical_key
            )
            
            return template
            
        except Exception as e:
            self.logger.error(
                "Failed to promote field in schema",
                document_type=document_type,
                field_name=field_name,
                error=str(e)
            )
            raise
